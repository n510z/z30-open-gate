# bench29 · Two outside owners, three pending frames, two release orders

**PC experiment only. No physical Z30 validation.** [Run public tests](../../README.md) · [Index](../../HISTORY.md)

This stage uses simulated services and local lab inputs. Historical scripts need files outside the public checkout.

[Original Russian field notes](README-RU.md)

R22 holds an independent reference through STOP. Tests release two outside owners before three pending frames and then reverse the order on the second boot. The new REC must wait. Both profiles produce four synthetic clips in total. The PC encodes H.264. Use the top-level verifier with --r22 --video for 216 decoded frames, 16 seeks and 48 negative checks.

## Sources and results

- [audit.py](audit.py)
- [dma.py](dma.py)
- [fixture.py](fixture.py)
- [monitor.py](monitor.py)
- [mux29.py](mux29.py)
- [panel.py](panel.py)
- [pipeline.py](pipeline.py)
- [verified.json](verified.json)

[Lab script](../check-bench29.ps1)
