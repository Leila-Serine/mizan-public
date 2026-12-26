# Rights, attribution and data policy

This public portfolio edition of **Mizān** contains selected original application code, project documentation and approved visual identity assets. It is provided for inspection of the project architecture and user experience. It is **not** a distribution of the underlying Zakat corpus or a hosted documentary service.

## Project code and identity

- No general open-source license has been selected for the original project code. Publication on GitHub does not by itself mean that the project is licensed for unrestricted reuse. GitHub's applicable terms and third-party component licenses remain in force.
- The Mizān wordmark, brand palette, banner and motion-study assets are presented as project identity. The project owner has confirmed that the motion study was created for the project with publication permission. The concept artwork is identified as a motion study, not a recording of the live application. No exclusive trademark or third-party copyright claim is asserted by this notice.
- Third-party frameworks, libraries, models, and fonts retain their respective licenses. The repository lists dependencies but does not package their installed software or model weights. Check and comply with the applicable licenses if you redistribute dependencies.

## External documentary sources

Filenames and bibliographic references in the code identify sources by name; they do not supply a copy of the works or grant rights over them.

| Indexed reference works | Rights status for redistribution |
|---|---|
| AAOIFI, Shari'ah Standard No. 35 (English and Arabic) | AAOIFI's published standards collection contains a restrictive copyright notice. Do not redistribute absent authorization or an applicable legal exception. |
| ZATCA publication, *Fiqh of Estimation in Calculating Zakāh* | The identified English first edition (2022) carries an all-rights-reserved notice. |
| Shihatah guide | Permission for redistribution has not been established. |
| Al-Faryan work | Permission for redistribution has not been established. |
| Al-Fuzai work | Permission for redistribution has not been established. |
| Kuwait Zakat House guide | Permission for redistribution has not been established. |

Publisher references:

- [AAOIFI published Shari'ah Standards collection, copyright notice](https://aaoifi.com/download/24233/)
- [ZATCA official publications — Fiqh of Estimation in Calculating Zakāh](https://zatca.gov.sa/en/MediaCenter/Publications/Documents/Fiqh%20of%20Zakat%20Estimation%20Book-En.pdf)
- [Algeria copyright legislation — WIPO Lex](https://www.wipo.int/wipolex/en/legislation/details/1194)

These references identify rights notices; a freely downloadable publication is not necessarily openly licensed for reuse. Exact editions and permitted uses should be confirmed with the relevant rights holders.

## Deliberately excluded

- Original PDF documents and page images, OCR outputs, transcribed tables, manual reference excerpts and corrected corpus fixtures.
- Derived corpora, extracted passage files, retrieval/evaluation reports containing source excerpts, and ChromaDB databases.
- Corpus preparation scripts containing source transcriptions, private diagnostics and old development experiments.
- Credentials, local environment files, private configuration, model weights, installed dependencies and the private repository's Git history.

The project includes an existing indexer and a test suite that document the methodology using original evaluation questions and reference identifiers. They require separately authorized inputs and do not include the documentary passages themselves.

## Dependencies and services

- The [multilingual-e5-small model card](https://huggingface.co/intfloat/multilingual-e5-small) declares an MIT license. Model weights are not bundled.
- The interface uses [Google Fonts](https://developers.google.com/fonts/) — Fraunces, DM Sans and IBM Plex Sans Arabic — under their applicable font licenses. Font files are not vendored in this repository.
- The code calls OpenRouter through an API. The terms and availability of a configured model or provider are separate from the project and do not grant documentary rights.
- See `frontend/package.json`, `frontend/package-lock.json` and `requirements-runtime.txt` for software dependency references.

## Running or deploying the application

Only use documents for which you have the necessary rights and permissions, including permission for processing, storage, transmission to external model providers and redistribution where applicable. The local PDF endpoint and quoted evidence are intended for authorized local use. Do not make these endpoints available to the general public without rights clearance and appropriate security and privacy protections.

Mizān is a documentary assistance prototype; it does not provide religious certification or individual legal or financial advice. This notice is a conservative project policy, not a legal opinion or a guarantee of copyright clearance.

