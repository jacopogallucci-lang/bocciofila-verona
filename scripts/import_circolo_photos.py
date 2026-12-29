#!/usr/bin/env python3
"""Extract authorized Bocciofila photos from official Circolo Verona PDF circulars."""
from pathlib import Path
import io
import json
import urllib.request
import fitz
from PIL import Image, ImageOps

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "media"
OUT.mkdir(exist_ok=True)
URLS = {
    "school": "https://www.circoloverona.unicredit.it/Verona/download/Circolari/2026/018%20Bocce%20-%20Scuola%20Bocce%20a%20San%20Michele%20Extra%20a%20Verona.pdf",
    "team": "https://www.circoloverona.unicredit.it/Verona/download/Circolari/2025/016%20Bocce%20-%20Tesseramento%20Anno%202025.pdf",
    "adults": "https://www.circoloverona.unicredit.it/Verona/download/Circolari/2025/063%20Bocce%20-%20Attivit%C3%A0%20Agonistica%20del%20mese%20di%20Aprile%202025.pdf",
    "tocati": "https://www.circoloverona.unicredit.it/Verona/download/Circolari/2025/114%20Bocce%20-%20Bocce%20al%20Tocat%C3%AC%202025%20-%20Aggiornamento.pdf",
}
HEADERS = {"User-Agent": "Mozilla/5.0 (compatible; BocciofilaVerona/1.0; photo archive)"}
def fetch(url):
    req=urllib.request.Request(url,headers=HEADERS)
    with urllib.request.urlopen(req,timeout=45) as response:
        body=response.read()
    if not body.startswith(b"%PDF"):
        raise ValueError("Fonte non PDF valida: "+url)
    return body

def candidates(pdf):
    doc=fitz.open(stream=pdf,filetype="pdf")
    seen=set()
    found=[]
    for page in doc:
        for record in page.get_images(full=True):
            xref=record[0]
            if xref in seen:
                continue
            seen.add(xref)
            try:
                raw=doc.extract_image(xref)
                im=Image.open(io.BytesIO(raw["image"]))
                if im.width<250 or im.height<160 or im.width*im.height<100000:
                    continue
                ratio=im.width/im.height
                if not 0.6<ratio<4:
                    continue
                found.append((im.width*im.height,im.copy().convert("RGB")))
            except Exception:
                continue
    return sorted(found,key=lambda v:v[0],reverse=True)

def save(image, filename, rotate_clockwise=False):
    # Image is the original embedded photo, scaled for web delivery.
    image=ImageOps.exif_transpose(image)
    if rotate_clockwise:
        image=image.transpose(Image.Transpose.ROTATE_270)
    image.thumbnail((1450,1050),Image.Resampling.LANCZOS)
    path=OUT/filename
    image.save(path,"JPEG",quality=82,optimize=True,progressive=True)
    print(f"Saved {path}: {image.width}x{image.height} ({path.stat().st_size} bytes)")
    return path

completed={}
for key,url in URLS.items():
    try:
        imgs=candidates(fetch(url))
        if not imgs:
            print("No suitable embedded photograph:",key)
            continue
        completed[key]=str(save(imgs[0][1],f"circolo-{key}-2025.jpg",rotate_clockwise=(key in ("adults","school"))).relative_to(ROOT))
        # Tocatì circular includes a second distinct photo in the same edition.
        if key=="tocati" and len(imgs)>1:
            completed["tocati_2"]=str(save(imgs[1][1],"circolo-tocati-2025-b.jpg").relative_to(ROOT))
    except Exception as exc:
        print(f"Could not import {key}: {exc}")
if len(completed)<2:
    raise SystemExit("Fewer than two photos imported; keeping website unchanged.")

data_path=ROOT/"content/site.json"
data=json.loads(data_path.read_text(encoding="utf-8"))
if "school" in completed and not data.get("school_photo"):
    data["school_photo"]=completed["school"]
if "team" in completed and not data.get("hero_photo"):
    data["hero_photo"]=completed["team"]
if "adults" in completed and not data.get("adult_photo"):
    data["adult_photo"]=completed["adults"]
if "tocati" in completed:
    data["tocati_photo"]=completed["tocati"]
data_path.write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
print("Imported:",completed)
