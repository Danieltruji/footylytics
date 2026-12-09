# ADR 0001: Licence the repo AGPL-3.0

**Status:** Accepted, 2026-12-08

**Context:** Detection and pitch keypoints use Ultralytics YOLO, which is licensed "AGPL-3.0". Distributing or serving code that links it requires the combined work to be AGPL-compatible. roboflow/sports reference code is MIT.

**Decision:** License Footylytics as AGPL-3.0-or-later.

**Consequences:**
- Anyone may reuse the code if they keep it open.
- The deployed viewer does not import YOLO; it only reads JSON. The network clause matters only if processing is ever offered as a service (P2). Swapping to an Apache-licensed detector (e.g. RT-DETR via Hugging Face) is the escape hatch.
