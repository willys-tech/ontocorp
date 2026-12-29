"""Local multilingual E5 encoder. This encoder returns vectors, never generated text."""
from functools import lru_cache
from pathlib import Path
import os
import numpy as np
import onnxruntime as ort
from tokenizers import Tokenizer

@lru_cache(maxsize=1)
def engine():
    model_dir = Path(os.getenv('MODEL_DIR', '/opt/ontocorp-model'))
    tokenizer = Tokenizer.from_file(str(model_dir / 'tokenizer.json'))
    tokenizer.enable_truncation(max_length=512)
    tokenizer.enable_padding(pad_id=1, pad_token='<pad>')
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    session = ort.InferenceSession(str(model_dir / 'model_quantized.onnx'), sess_options=opt, providers=['CPUExecutionProvider'])
    return tokenizer, session

def encode(texts, query=False):
    if not texts: return []
    tokenizer, session = engine()
    encoded = tokenizer.encode_batch([('query: ' if query else 'passage: ') + t for t in texts])
    ids = np.array([e.ids for e in encoded], dtype=np.int64)
    mask = np.array([e.attention_mask for e in encoded], dtype=np.int64)
    inputs = {'input_ids': ids, 'attention_mask': mask}
    if any(i.name == 'token_type_ids' for i in session.get_inputs()):
        inputs['token_type_ids'] = np.zeros_like(ids)
    hidden = session.run(None, inputs)[0]
    pooled = (hidden * mask[:,:,None]).sum(axis=1) / np.maximum(mask.sum(axis=1)[:,None], 1)
    pooled = pooled / np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-12)
    return pooled.astype(np.float32).tolist()
