FROM python:3.12-slim
WORKDIR /lab
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 TOKENIZERS_PARALLELISM=false MODEL_DIR=/opt/ontocorp-model PYTHONPATH=/lab
COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
# E5의 ONNX 변환본은 문장을 숫자 벡터로 바꾸는 인코더이며 생성형 LLM이 아닙니다.
ARG MODEL_REV=ae61bf0193ce3851dc8a45147e459b04ed783d8a
RUN mkdir -p /opt/ontocorp-model && python -c "import urllib.request; b='https://huggingface.co/Xenova/multilingual-e5-small/resolve/${MODEL_REV}/'; [(print('Downloading',n,flush=True),urllib.request.urlretrieve(b+p,'/opt/ontocorp-model/'+n)) for n,p in [('tokenizer.json','tokenizer.json'),('model_quantized.onnx','onnx/model_quantized.onnx')]]"
COPY app ./app
COPY data ./data
RUN mkdir -p /lab/workspace
EXPOSE 8080
CMD ["uvicorn","app.main:app","--host","0.0.0.0","--port","8080"]
