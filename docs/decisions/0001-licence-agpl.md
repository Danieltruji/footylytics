# Decision 1: Licence the project AGPL-3.0

*2026-12-08*

**Problem:** Detection and pitch keypoints use Ultralytics YOLO, which is licensed AGPL-3.0. Distributing
or serving code that links it requires the combined work to be AGPL-compatible. The roboflow/sports
reference code is MIT.

**Decision:** License Footylytics as AGPL-3.0-or-later.

**Why:** It is the only licence that lets the project use the YOLO stack as is. The viewer itself
never imports YOLO (it only reads JSON), so the network clause would matter only if processing were
offered as a service.

**Trade-offs:** Anyone may reuse the code, provided they keep it open. If a more permissive licence is
ever needed, the escape hatch is an Apache-licensed detector (e.g. RT-DETR via Hugging Face).
