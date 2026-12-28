# Local encoder

The bundled model is the quantized ONNX export of the Sentence Transformers all-MiniLM-L6-v2 model. These model files are reused without further changes. Their license is Apache 2.0, reproduced in LICENSE.txt.

- Original model and authors: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- ONNX conversion by Xenova: https://huggingface.co/Xenova/all-MiniLM-L6-v2
- Model: https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/onnx/model_quantized.onnx
- Tokenizer: https://huggingface.co/Xenova/all-MiniLM-L6-v2/resolve/main/tokenizer.json

CodeMind applies attention-mask mean pooling and L2 normalization. Its input limit is 256 tokens. This is a general English sentence encoder. Keyword and symbol scores complement it for code.
