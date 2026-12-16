# Third-Party Notices, Licensing & Trademark Disclaimers

This document clarifies intellectual property ownership, external runtime dependency licenses, user-supplied data responsibilities, and trademark independence for `orienteering-course-setter`.

---

## 1. Original Repository Work (MIT License)

All source code (`scripts/*.py`, `evals/*.py`), documentation (`SKILL.md`, `README*.md`, `references/*.md`), synthetic demo maps (`demos/*`), tactical SVG illustrations (`references/diagrams/*.svg`), and built-in analytical geometric glyphs (`scripts/iof_symbols.py`, `draw_713_refreshment` in `scripts/render_course.py`) in this repository are original, clean-room creations licensed under the **MIT License** (see [LICENSE](LICENSE)).

---

## 2. Unbundled External Runtime Dependencies

This repository does **not** bundle or redistribute third-party binaries or libraries. Users install runtime dependencies separately and are responsible for complying with their respective licenses:

| Dependency | Purpose | Upstream License | Notice & Compliance Obligation |
| :--- | :--- | :--- | :--- |
| **PyMuPDF (`pymupdf` / `fitz`, powered by MuPDF)** | Vector PDF parsing, rasterization, and PDF/PNG overprint rendering | **GNU AGPLv3** *(or commercial license via Artifex Software, Inc.)* | Users distributing modified versions or operating this tool over a network (e.g., SaaS / web API) while linked against AGPLv3 PyMuPDF must review and comply with GNU AGPLv3 obligations or obtain an upstream commercial license. |
| **Pillow (`PIL`)** | Image processing and contact-sheet / raster obstacle analysis | **HPND / MIT-CMU** | Permissive open-source license; not bundled. |
| **Node.js** *(optional)* | Offline syntax verification (`node --check`) of generated HTML reviewers | **MIT License** | Optional external tool; not bundled. |

---

## 3. Zero Redistributed Maps or Proprietary Symbol Sets

This repository contains **zero** third-party competition maps, **zero** IOF specification PDF extracts or reproduced diagrams, **zero** OpenOrienteering Mapper GPLv3 symbol-set files, and **zero** Purple Pen `symbols.xml` files.

- If a user optionally supplies external files at runtime—such as `.omap`, `.pdf`, `.png`/`.jpg` base maps or a local `--symbols-xml` file—those inputs remain governed by their respective copyright holders and licenses (e.g., GPLv3 for OpenOrienteering Mapper distributed symbol packs, or event organizer / cartographer map copyrights).
- Users are solely responsible for ensuring they hold valid permissions or licenses for any base maps they parse, modify, or redistribute, and for not crawling or scraping third-party simulator platforms or event portals without authorization.

---

## 4. Trademarks, Normative Independence & Non-Affiliation

`orienteering-course-setter` is an **independent open-source research and engineering project**. It is **not** affiliated with, sponsored by, endorsed by, or certified by any of the following organizations, event brands, or software projects:

- **International Orienteering Federation (IOF)** (`IOF`, `ISOM`, `ISSprOM`, `WOC`, `JWOC`, `EOC`, `IOF Control Descriptions`, `IOF Data Standard`)
- **International World Games Association (IWGA)** (`The World Games`)
- **OpenOrienteering** (`OpenOrienteering Mapper` / `.omap`)
- **Purple Pen** (`.ppen`)
- **World of O** (`Course of the Year` / `Route to Christmas`)
- **Jukola**, **British Orienteering**, **Orienteering Australia**, **Orienteering New Zealand**, **Chinese Orienteering Association**, **HKOC**, **O-SIM**, or any event organizers referenced in empirical benchmark tables.

All third-party marks, file-format identifiers, and competition names appear strictly for nominative technical interoperability, citation of public rules/specifications, and scholarly empirical commentary. Quantitative rule parameters (such as scales, millimeter symbol geometry, winning-time windows, and numeric control codes) represent uncopyrightable functional interoperability specifications implemented cleanly without copying upstream source code or artwork.
