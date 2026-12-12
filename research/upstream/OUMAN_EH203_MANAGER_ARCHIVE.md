# EH-203 Manager upstream source archive

Source: https://github.com/ollavarma-create/ouman-eh203
Pinned commit: 6e98af6f923d75d446fed39fa24db09e35cc5ba0
Upstream tree: 504957e3c701824daf14f8df42fa1c3e3909b2e1
Original MIT license and copyright retained in ouman-eh203-manager/LICENSE. Third-party notices and licenses remain with the source. This is a separate upstream archive, not an OpenHVAC native driver or proof of compatibility.

Imported 148 tracked files, including source, docs, research scripts, packaging and tests. The two upstream raw backup fixture files under tests/fixtures were deliberately omitted to avoid republishing controller captures; fetch them from the pinned upstream if appropriate for authorized local testing. Tests depending on those fixtures cannot run unchanged without them. No binaries copied. Nested workflows are archival only.

Upstream reports hardware-tested writing for EH-203 firmware 2.15, including 87 mapped settings after a staged restore. OpenHVAC has not independently reproduced this result. EH-201/V, EH-201/L, EH-202 and other variants must remain read-only until hardware validation. No integration or live write authorization changes are made by this import.
