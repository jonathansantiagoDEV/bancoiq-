import io, os, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault("DATABASE_URL", "sqlite://")
from PIL import Image
from app.services.ingestion import image_for_ai, prepare_image

def _img():
    img = Image.new("RGBA", (200, 100), (0, 0, 0, 0))
    for x in range(20, 180):
        for y in range(40, 60):
            img.putpixel((x, y), (0, 0, 0, 255))
    return img

def test_transparente_vira_fundo_branco():
    lo, hi = prepare_image(_img()).getextrema()
    assert lo == 0 and hi > 200, (lo, hi)
    p = Path("/tmp/s301-transparente.png"); _img().save(p)
    data, _ = image_for_ai(p)
    lo, hi = Image.open(io.BytesIO(data)).convert("L").getextrema()
    assert lo < 30 and hi > 200, (lo, hi)
