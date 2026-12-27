from pathlib import Path
from bno import publish
import glob
p = Path("fonts/../README.md")
from PIL import Image
Image.new("RGB", (1080, 1350), (15, 17, 21)).save("/tmp/t.jpg")
print("ASSET", publish.buffer_upload(Path("/tmp/t.jpg")))
