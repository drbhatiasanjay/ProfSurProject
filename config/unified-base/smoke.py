"""Prove offline layout, table and OCR assets can be used in the base."""

import hashlib
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import tiktoken
import torch
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.base_models import InputFormat
from docling.datamodel.pipeline_options import EasyOcrOptions, PdfPipelineOptions
from docling.document_converter import DocumentConverter, PdfFormatOption
from PIL import Image, ImageDraw, ImageFont
from reportlab.pdfgen.canvas import Canvas


def main() -> None:
    if torch.version.cuda is not None:
        raise RuntimeError("The integrated runtime requires the CPU Torch build")
    models = Path(os.environ["DOCLING_ARTIFACTS_PATH"])
    manifest = json.loads(Path(__file__).with_name("models.json").read_bytes())
    for item in manifest:
        with (models / item["path"]).open("rb") as source:
            if hashlib.file_digest(source, "sha256").hexdigest() != item["sha256"]:
                raise ValueError(f"Model SHA-256 mismatch for {item['path']}")
    source_text = "Offline tokenizer smoke"
    encoder = tiktoken.get_encoding("cl100k_base")
    if encoder.decode(encoder.encode(source_text)) != source_text:
        raise RuntimeError("Offline tokenizer failed to round-trip text")
    print("Verified offline tokenizer", flush=True)
    for path in (Path("/app"), Path("/var/www/root"), Path("/var/www/pre-ipo")):
        if path.is_dir() and any(path.iterdir()):
            raise ValueError(f"The dependency image must start with an empty {path}")
    with TemporaryDirectory() as temporary:
        text_pdf = Path(temporary) / "digital.pdf"
        canvas = Canvas(str(text_pdf))
        canvas.drawString(72, 720, "OFFLINE FILING SMOKE")
        canvas.save()
        scanned_pdf = Path(temporary) / "scanned.pdf"
        image = Image.new("RGB", (800, 240), "white")
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 42)
        ImageDraw.Draw(image).text((30, 80), "OFFLINE SCAN SMOKE", font=font, fill="black")
        image.save(scanned_pdf, resolution=150)
        for source, scanned in ((text_pdf, False), (scanned_pdf, True)):
            options = PdfPipelineOptions(
                artifacts_path=str(models),
                do_ocr=scanned,
                accelerator_options=AcceleratorOptions(device=AcceleratorDevice.CPU),
            )
            if scanned:
                options.ocr_options = EasyOcrOptions(
                    lang=["fr", "de", "es"],
                    force_full_page_ocr=True,
                    model_storage_directory=str(Path.home() / ".EasyOCR/model"),
                    download_enabled=False,
                )
            converter = DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=options)})
            text = converter.convert(source).document.export_to_markdown().upper()
            if "OFFLINE" not in text or "SMOKE" not in text:
                raise RuntimeError(f"Offline extraction failed for {source.name}")
            print(f"Verified offline extraction for {source.name}", flush=True)


if __name__ == "__main__":
    main()
