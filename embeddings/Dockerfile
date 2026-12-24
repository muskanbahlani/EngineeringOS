# Turns text into numbers (embeddings), on your own computer. It is free, and the
# text of your documents does not leave the computer for this step.
#
# llama.cpp runs the model EmbeddingGemma. The model is downloaded once, while this
# image is built. By using it you accept https://ai.google.dev/gemma/terms
FROM python:3.13-slim AS model
COPY download_model.py .
RUN python download_model.py /model.gguf

FROM ghcr.io/ggml-org/llama.cpp:server-b13642
COPY --from=model /model.gguf /model.gguf
# 2048 tokens is the longest text this model can read.
CMD ["--model", "/model.gguf", "--embeddings", "--ctx-size", "2048", "--batch-size", "2048", "--ubatch-size", "2048", "--parallel", "1"]
