"""Turn a Hugging Face Whisper model into the ONNX layout transformers.js loads in the browser.

Run by .github/workflows/pages.yml:  python tools/export_model.py MODEL_ID OUT_DIR
"""
import shutil
import sys
import tempfile
from pathlib import Path

from onnxruntime.quantization import QuantType, quantize_dynamic
from optimum.exporters.onnx import main_export

model_id, out = sys.argv[1], Path(sys.argv[2])
with tempfile.TemporaryDirectory() as tmp:
    raw, ready = Path(tmp) / "raw", Path(tmp) / "ready"
    main_export(model_id, output=raw, task="automatic-speech-recognition-with-past")
    (ready / "onnx").mkdir(parents=True)
    for name in ("encoder_model", "decoder_model_merged"):  # the two files transformers.js asks for
        quantize_dynamic(raw / f"{name}.onnx", ready / "onnx" / f"{name}_quantized.onnx", weight_type=QuantType.QUInt8,
                         extra_options={"EnableSubgraph": True})  # the merged decoder keeps its weights inside If branches
    for f in list(raw.glob("*.json")) + list(raw.glob("*.txt")):  # config, tokenizer and preprocessor files
        shutil.copy(f, ready)
    assert (ready / "tokenizer.json").exists() and (ready / "preprocessor_config.json").exists(), "export missed tokenizer files"
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(ready, out)  # only a finished export lands in OUT_DIR, so the cache never keeps half a model
