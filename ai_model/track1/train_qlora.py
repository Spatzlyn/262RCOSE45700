"""Single-GPU Gemma 4 QLoRA with strict assistant-only loss (no Test input).

--check-only is CPU-safe and validates every input; GPU mode requires a local
verified checkpoint. No checkpoint or source data is downloaded or published.
"""
import argparse
import gc
import json
import math
from pathlib import Path
import random
import re

from ai_model.track1.prepare_sft import ROOT, VERSION, MODEL_ID, REVISION, get_prompt, resolve_image
from backend.scorer.v11.contract import validate
from backend.tools.prepare_independent_track1 import sha, write_json


def check_manifest(path, root):
    m=json.loads(path.read_text(encoding='utf-8'))
    if (m.get('schema_version'),m.get('model_id'),m.get('revision'))!=(VERSION,MODEL_ID,REVISION):
        raise ValueError('Wrong schema / base model revision')
    meta,_,_=get_prompt(m['prompt']['version'])
    if any(m['prompt'].get(k)!=meta[k] for k in ('system_sha256','task_sha256')):
        raise ValueError('Prompt hash mismatch')
    if not m.get('rows') or m.get('n_train')!=len(m['rows']) or m.get('test_rows_exported')!=0:
        raise ValueError('Empty or invalid Train manifest')
    seen=set()
    for row in m['rows']:
        iid=row['item_id']
        if (iid in seen or iid.startswith(('pilot_','candidate_')) or row['split']!='train'
                or sha(resolve_image(root,row['image_relpath']))!=row['image_sha256']
                or not row.get('reference_version') or not re.fullmatch(r'[0-9a-f]{64}',row.get('reference_sha256',''))):
            raise ValueError(f'Invalid Train item {iid}')
        seen.add(iid)
        if (errors:=validate(row['assistant_target'],iid)):
            raise ValueError(f'{iid}: {errors}')
    return m


def messages_for(row, image, prompt_version):
    _,system,task=get_prompt(prompt_version)
    prefix,encoded=task.split('\n',1)
    task=json.loads(encoded)
    task['item_id']=row['item_id']
    return [{'role':'system','content':system},
            {'role':'user','content':[{'type':'image','url':str(image)},
                 {'type':'text','text':prefix+'\n'+json.dumps(task,ensure_ascii=False)}]}]


def assistant_mask(prefix_ids, full_ids):
    """Fail closed on template or image-token misalignment; never train prompt tokens."""
    if len(full_ids)<=len(prefix_ids) or full_ids[:len(prefix_ids)]!=prefix_ids:
        raise ValueError('Full conversation does not have the exact prompt token prefix')
    return [-100]*len(prefix_ids)+full_ids[len(prefix_ids):]


def encode(processor,row,image,prompt_version,device,max_length):
    import torch
    from PIL import Image
    msg=messages_for(row,image,prompt_version)
    answer=json.dumps(row['assistant_target'],ensure_ascii=False,separators=(',',':'))
    full=msg+[{'role':'assistant','content':answer}]
    with Image.open(image) as handle:
        rgb=handle.convert('RGB')
    def tokenize(messages, generate):
        rendered=processor.apply_chat_template(messages,tokenize=False,add_generation_prompt=generate,enable_thinking=False)
        if image.name in rendered:
            raise ValueError('Source filename leaked into rendered prompt')
        return processor(text=rendered,images=rgb,return_tensors='pt',images_kwargs={'max_soft_tokens':280},truncation=False)
    p=tokenize(msg,True)
    f=tokenize(full,False)
    pids,fids=p['input_ids'][0].tolist(),f['input_ids'][0].tolist()
    if len(fids)>max_length:
        raise ValueError(f"{row['item_id']}: full sequence too long ({len(fids)}); no truncation allowed")
    labels=assistant_mask(pids,fids)
    if f.get('attention_mask') is not None:
        labels=[label if include else -100 for label,include in zip(labels,f['attention_mask'][0].tolist())]
    if all(label==-100 for label in labels):
        raise ValueError('No supervised tokens')
    f['labels']=torch.tensor([labels],dtype=torch.long)
    return {k:v.to(device) for k,v in f.items()}


def verify_checkpoint(directory):
    entries=json.loads((ROOT/'ai_model/inference/runtime_inputs/model_file_hashes.json').read_text(encoding='utf-8'))
    for entry in entries:
        file=directory/entry['file']
        if not file.is_file() or file.stat().st_size!=entry['size_bytes'] or sha(file)!=entry['sha256']:
            raise ValueError('Fixed Gemma checkpoint mismatch: '+entry['file'])


def train(a,m):
    import torch
    import transformers
    import bitsandbytes
    import peft
    from transformers import AutoProcessor, BitsAndBytesConfig, Gemma4ForConditionalGeneration, set_seed
    from peft import LoraConfig, PeftModel, get_peft_model, prepare_model_for_kbit_training
    if not torch.cuda.is_available() or not torch.cuda.is_bf16_supported():
        raise RuntimeError('A CUDA GPU with BF16 support is required; no CPU fallback')
    verify_checkpoint(a.model_dir)
    set_seed(a.seed)
    device='cuda:0'
    quant=BitsAndBytesConfig(load_in_4bit=True,bnb_4bit_quant_type='nf4',bnb_4bit_use_double_quant=True,bnb_4bit_compute_dtype=torch.bfloat16)
    def base():
        return Gemma4ForConditionalGeneration.from_pretrained(a.model_dir,dtype=torch.bfloat16,
            device_map={'':'cuda:0'},local_files_only=True,trust_remote_code=False,quantization_config=quant,
            attn_implementation={'text_config':'sdpa','vision_config':'sdpa','audio_config':'eager'})
    processor=AutoProcessor.from_pretrained(a.model_dir,local_files_only=True,trust_remote_code=False)
    processor.image_processor.max_soft_tokens=280
    model=prepare_model_for_kbit_training(base(),use_gradient_checkpointing=True,
                                         gradient_checkpointing_kwargs={'use_reentrant':False})
    model.config.use_cache=False
    targets=[n for n,_ in model.named_modules() if 'language_model' in n and n.rsplit('.',1)[-1] in ('q_proj','k_proj','v_proj','o_proj')]
    if not targets:
        raise ValueError('No language attention projections matched; inspect Gemma module paths before training')
    model=get_peft_model(model,LoraConfig(r=a.rank,lora_alpha=2*a.rank,lora_dropout=.05,target_modules=targets,bias='none',task_type='CAUSAL_LM'))
    params=[p for p in model.parameters() if p.requires_grad]
    if not params:
        raise ValueError('No trainable adapter parameters')
    optimizer=torch.optim.AdamW(params,lr=a.lr)
    rows=m['rows']
    # Verify every template and loss-mask before updating any parameter.
    for row in rows:
        encoded=encode(processor,row,resolve_image(a.images_root,row['image_relpath']),m['prompt']['version'],device,a.max_length)
        del encoded
    a.out.mkdir(parents=True,exist_ok=False)
    metrics=[]
    model.train()
    for epoch in range(a.epochs):
        ordered=list(rows)
        random.Random(a.seed+epoch).shuffle(ordered)
        for start in range(0,len(ordered),a.grad_accum):
            batch=ordered[start:start+a.grad_accum]
            optimizer.zero_grad(set_to_none=True)
            for row in batch:
                inputs=encode(processor,row,resolve_image(a.images_root,row['image_relpath']),m['prompt']['version'],device,a.max_length)
                with torch.autocast(device_type='cuda',dtype=torch.bfloat16):
                    loss=model(**inputs).loss
                if not torch.isfinite(loss):
                    raise RuntimeError('Non-finite training loss')
                metrics.append({'epoch':epoch+1,'item_id':row['item_id'],'loss':float(loss.detach().cpu()),'supervised_tokens':int((inputs['labels']!=-100).sum().item())})
                (loss/len(batch)).backward()
                del inputs,loss
            torch.nn.utils.clip_grad_norm_(params,1.0,error_if_nonfinite=True)
            optimizer.step()
    adapter=a.out/'adapter'
    model.save_pretrained(adapter,safe_serialization=True)
    # Reload onto a fresh fixed checkpoint and run one Train-only forward pass.
    del optimizer,params,model
    gc.collect(); torch.cuda.empty_cache()
    reloaded=PeftModel.from_pretrained(base(),adapter,is_trainable=False)
    reloaded.eval()
    row=rows[0]
    inp=encode(processor,row,resolve_image(a.images_root,row['image_relpath']),m['prompt']['version'],device,a.max_length)
    with torch.no_grad():
        reload_loss=float(reloaded(**inp).loss.detach().cpu())
    if not math.isfinite(reload_loss):
        raise RuntimeError('Reloaded adapter produced non-finite loss')
    write_json(a.out/'training_record.json',{'status':'trained_and_reloaded','manifest_sha256':sha(a.manifest),
        'model_id':MODEL_ID,'revision':REVISION,'prompt':m['prompt'],'split_version':m['split_version'],
        'n_train':m['n_train'],'test_rows_used':0,'image_max_soft_tokens':280,'quantization':'nf4','dtype':'bfloat16',
        'rank':a.rank,'alpha':2*a.rank,'lr':a.lr,'epochs':a.epochs,'gradient_accumulation':a.grad_accum,'max_length':a.max_length,'seed':a.seed,
        'target_modules':targets,'loss_mask':'assistant_suffix_only_exact_prefix','metrics':metrics,'reload_train_loss':reload_loss,
        'environment':{'torch':torch.__version__,'transformers':transformers.__version__,'peft':peft.__version__,'bitsandbytes':bitsandbytes.__version__,'gpu':torch.cuda.get_device_name(0)},
        'adapter_sha256':{p.name:sha(p) for p in adapter.iterdir() if p.is_file()}})


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest',type=Path,required=True)
    p.add_argument('--images-root',type=Path,required=True)
    p.add_argument('--check-only',action='store_true')
    p.add_argument('--model-dir',type=Path)
    p.add_argument('--out',type=Path)
    p.add_argument('--rank',type=int,default=8)
    p.add_argument('--lr',type=float,default=1e-4)
    p.add_argument('--epochs',type=int,default=1)
    p.add_argument('--grad-accum',type=int,default=4)
    p.add_argument('--max-length',type=int,default=8192)
    p.add_argument('--seed',type=int,default=42)
    a=p.parse_args()
    m=check_manifest(a.manifest,a.images_root)
    if a.check_only:
        print(json.dumps({'manifest_valid':True,'n_train':m['n_train'],'training_executed':False,'gpu_loaded':False}))
        return
    if not a.model_dir or not a.out or a.out.exists() or min(a.rank,a.epochs,a.grad_accum,a.max_length)<1 or not math.isfinite(a.lr) or a.lr<=0:
        p.error('Training requires a verified local model, new output dir and positive parameters')
    train(a,m)


if __name__=='__main__':
    main()
