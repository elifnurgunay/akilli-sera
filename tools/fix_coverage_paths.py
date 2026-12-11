"""coverage/*.xml içindeki dosya yollarını depo köküne göre yazar.

Her modülün testleri kendi klasöründe çalıştığı için coverage.py yolları
paket klasörüne göre yazar (ör. main.py). SonarQube ise depo kökünden bakar
(modules/simulator/sim/main.py). Bu betik yolları depo köküne çevirir; böylece
rapor hem CI'da hem Docker içindeki tarayıcıda aynı şekilde eşleşir.

python tools/fix_coverage_paths.py
"""
import xml.etree.ElementTree as ET
from pathlib import Path

root = Path(__file__).resolve().parent.parent

for path in sorted((root / "coverage").glob("*.xml")):
    tree = ET.parse(path)
    sources_el = tree.find("sources")
    sources = [Path(s.text) for s in sources_el] if sources_el is not None else []
    for cls in tree.iter("class"):
        fn = cls.get("filename", "")
        if (root / fn).is_file():
            continue  # zaten depo köküne göre
        for src in sources:
            full = (src / fn).resolve()
            if full.is_file():
                cls.set("filename", full.relative_to(root).as_posix())
                break
    if sources_el is not None:
        for s in list(sources_el):
            sources_el.remove(s)
        ET.SubElement(sources_el, "source").text = "."
    tree.write(path, encoding="utf-8", xml_declaration=True)
    print(f"{path.relative_to(root).as_posix()} düzeltildi")
