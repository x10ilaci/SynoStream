# Graphic asset provenance inventory

This inventory records evidence already present in this checkout and the supplied source packages. A recorded attribution is not an independently verified redistribution permission. No asset has been removed or replaced during this audit.

| Files / group | Origin recorded in this project | Recorded licence / restrictions | Evidence / gaps |
| --- | --- | --- | --- |
| `enterprise/frames/*.png` (211 cropped renders), `enterprise/animation.json` | Enterprise-D model by David Metlesits; Blender conversion by Fabio A. Correa; user supplied rendered animation | Source readme reportedly permits non-profit use; keep model credit visible. Star Trek marks belong to Paramount/CBS. This is not a GPL grant for the model/rendered imagery. | [Bundled model credits](enterprise/MODEL_CREDITS.md), source: <https://trekmeshes.eu/download/dl196/USSEnterpriseD>. Original mesh/textures and complete upstream terms are absent from this checkout. |
| `walle/frames/*.png` (229 cropped renders), `walle/animation.json` | Wall-E model by Juliestrator / JulianneS; user supplied new animation and renders | Bundled model metadata records CC BY 4.0: attribution, licence link and modification notice required. WALL-E character belongs to Disney/Pixar; the model licence does not grant trademark rights. | [Bundled model credits](walle/MODEL_CREDITS.md); source: <https://sketchfab.com/3d-models/wall-e-1095bf6b98514b368cf7f450297f6e54>. Original mesh/textures are not shipped here. Animation hierarchy and rendering were modified for the supplied scene. |
| `spiderman-colgado-02.gif`, `spiderman-clean.png` | User supplied GIF; PNG is its cleaned transparency derivative | **No author, upstream source URL or redistribution licence established.** Spider-Man character/branding is third-party intellectual property. Do not infer a licence from the upload or from source-code licensing. | Missing-source list below. PNG cleanup does not establish ownership of the original drawing. |
| `worker3d/**/*.png` (244 renders), `poster_worker.json` | Locally developed/rendered worker animation using user-supplied Emmet / LEGO reference imagery | **Mesh/artwork provenance and a separate redistribution licence are not established in the repository.** LEGO/Emmet character and brand rights are separate from the source-code licence. No LEGO logo is evidence of a licence. | Missing-source list below; JSON describes rendering/rig, not a licence grant. Original modelling inputs and complete production provenance need confirmation. |
| `tmdb.png`, `tmdb.svg` | TMDB branding used for the metadata provider | Third-party logo; use is governed by TMDB's branding/API conditions, not automatically by this repository's GPL source-code licence. | No standalone image licence/source acquisition record is bundled; upstream source/version should be confirmed. |
| `synostream.ico`, `synostream.svg` | SynoStream project branding | Project-specific artwork. Authoring/source record and separate artwork licence are not documented in these files. | Included for completeness; no external creator or licence is invented. |

## Missing / unverified provenance requiring an owner's decision

- Spider-Man GIF and cleaned PNG: original artist, exact upstream source and permission to redistribute.
- `worker3d` and its appearance/model inputs: exact authoring provenance and applicable character/model/artwork permissions.
- TMDB logo acquisition/version and applicable branding permission; SynoStream logo authoring record.
- Enterprise: complete original non-profit terms and whether they fit the intended distribution.

Nothing in this list has been removed, relicensed or approved for a new distribution. This task only creates an inventory.

## Android copies

The worker frames under `../android/app/src/main/assets/worker3d/` and the scene metadata under `../android/app/src/main/res/raw/poster_worker.json` are copies of the worker animation above. They have the same provenance gaps. Android's project icon is separately listed in [the Android inventory](../android/ASSET_PROVENANCE.md).

Qt translations, software libraries, fonts provided by the operating system and the separately downloaded mpv are outside this image/model/GIF inventory; their software notices remain in `THIRD_PARTY_NOTICES.md` and the release licence files.
