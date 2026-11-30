# RetroBat inventory sources

These are unmodified configuration sources, not bundled emulator binaries.
Copyright belongs to the RetroBat contributors.

| File | Version/revision | SHA-256 |
| --- | --- | --- |
| `es_systems-8.3.1.cfg` | RetroBat 8.3.1, `ec36b1310a72c9ba5cd159525f96bbf0246170aa` | `ab9ddf3a05cc93d3d1b54f0d47e4e9796c0e3bb226857c45501f0422e5bc476a` |
| `es_systems-fe51b2d.cfg` | Upstream `main` observed 2026-11-28, `fe51b2d22b88d9b20a347851f83416596acde0ff` | `217e19443cecfebdf6843cc82534717dbf3de6328598500e9cc8499430eeadeb` |

Source path in both revisions: `system/templates/emulationstation/es_systems.cfg`
in [RetroBat-Official/retrobat](https://github.com/RetroBat-Official/retrobat).
The second file is comparison evidence only; it is **not the support pin**.
XML comments remain in the source but are not active system rows.
`.gitattributes` prevents Git newline conversion from invalidating these hashes
on Windows.

[RetroBat's versioned license statement](https://github.com/RetroBat-Official/retrobat/blob/ec36b1310a72c9ba5cd159525f96bbf0246170aa/README.md)
licenses team-written code under LGPL v3 unless an upstream license applies.
It separately describes project-wide media/content under CC BY-NC-SA 4.0.
The LGPL text is retained in [COPYING.LESSER](COPYING.LESSER); its accompanying
GPL v3 text is in the repository [LICENSE](../../../LICENSE).
No RetroBat branding/media, proprietary games or commercial distribution rights
are included or implied.

To retrieve an exact source again (read-only network operation):

```sh
curl -fLsS https://raw.githubusercontent.com/RetroBat-Official/retrobat/ec36b1310a72c9ba5cd159525f96bbf0246170aa/system/templates/emulationstation/es_systems.cfg -o docs/windows/sources/es_systems-8.3.1.cfg
curl -fLsS https://raw.githubusercontent.com/RetroBat-Official/retrobat/fe51b2d22b88d9b20a347851f83416596acde0ff/system/templates/emulationstation/es_systems.cfg -o docs/windows/sources/es_systems-fe51b2d.cfg
```
