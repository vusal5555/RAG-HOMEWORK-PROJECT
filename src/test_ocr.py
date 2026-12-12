import pymupdf
import pytesseract
from PIL import Image

file_path = "corpus/runbooks/customer-ops/vip-escalation.pdf"

with pymupdf.open(file_path) as pdf:
    page = pdf[0]

    pixmap = page.get_pixmap(dpi=300)

    image = Image.frombytes(
        "RGB",
        (pixmap.width, pixmap.height),
        pixmap.samples,
    )

    text = pytesseract.image_to_string(image)

    print(text)
