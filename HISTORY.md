# Experiment index

[Home](README.md) · [Русский](HISTORY.ru.md) · [Build](BUILD.md)

[TEST 3 and OG CHECK 1.1](og-check/README.md) · [17 ARM scenarios](og-check/BUILD.md) · [Synthetic results](og-check/evidence.json)

PC only. The archive retains original lab notes in Russian, with English summaries, scripts and evidence. Use the current top-level instructions for the public checkout.

## Module history

- [R1 · Photo guides and LUT preview](lab/Z30-DEV/README.md)
- [R2 · Snake and the second SD layout](lab/Z30-R2/README.md)
- [R3 · Level and Dendy test cartridge](lab/Z30-R3/README.md)
- [R4 · First SDK profile selection and geometry checks](lab/Z30-R4/README.md)
- [R5 · 3780-line window command on the virtual drive](lab/Z30-R5/README.md)
- [R6 · Menu, recorder and allocation calls](lab/Z30-R6/README.md)
- [R7 · Recording session and transport checks](lab/Z30-R7/README.md)
- [R8 · Applying a profile and two REC events](lab/Z30-R8/README.md)
- [R9 · Keep the selected rate in the temporary request](lab/Z30-R9/README.md)
- [R10 · Sensor transition on REC](lab/Z30-R10/README.md)
- [R11 · Module owns buffer creation and release](lab/Z30-R11/README.md)
- [R12 · First request before preview startup](lab/Z30-R12/README.md)
- [R13 · Retry after MOV failure](lab/Z30-R13/README.md)
- [R14 · Preview and recording geometry comparison](lab/Z30-R14/README.md)
- [R15 · Automatic switch on REC](lab/Z30-R15/README.md)
- [R16 · C1.20 preview settings and RAW scaling](lab/Z30-R16/README.md)
- [R17 · Returning to preview after STOP](lab/Z30-R17/README.md)
- [R18 · Geometry from the sensor task to the recorder](lab/Z30-R18/README.md)
- [R19 · Intermediate buffers and ISP inputs](lab/Z30-R19/README.md)
- [R20 · Ownership of output descriptors](lab/Z30-R20/README.md)
- [R21 · Delayed buffer return after STOP](lab/Z30-R21/README.md)
- [R22 · Shared YUV queue with outstanding frames](lab/Z30-R22/README.md)
- [R23 · Measured Z50 mode table and third-bank experiment](lab/bench30/README.md)

## Test benches

- [bench8 · Frame-by-frame MOV checks](lab/bench8/README.md)
- [bench9 · Scheduling and recovery](lab/bench9/README.md)
- [bench10 · Startup and profile selection](lab/bench10/README.md)
- [bench11 · Recording routes and rates](lab/bench11/README.md)
- [bench12 · Admission checks and recovery](lab/bench12/README.md)
- [bench13 · Repeated sessions and legacy apps](lab/bench13/README.md)
- [bench14 · Cold startup and sequence faults](lab/bench14/README.md)
- [bench15 · Storage errors](lab/bench15/README.md)
- [bench16 · Frontend request and recovery](lab/bench16/README.md)
- [bench17 · RAW resizing and negative controls](lab/bench17/README.md)
- [bench18 · Descriptor ownership and storage](lab/bench18/README.md)
- [bench19 · MOV indexing, seek and capacity tests](lab/bench19/README.md)
- [bench20 · Recording lifecycle and thumbnail failure](lab/bench20/README.md)
- [bench21 · REC through the UI queue](lab/bench21/README.md)
- [bench22 · Restore after STOP and a late response](lab/bench22/README.md)
- [bench23 · Active geometry at REC and STOP](lab/bench23/README.md)
- [bench24 · Four resize buffers and DMA monitoring](lab/bench24/README.md)
- [bench25 · Trace tagged input frames to the final MOV](lab/bench25/README.md)
- [bench26 · Follow the native recording submission path](lab/bench26/README.md)
- [bench27 · Track YUV descriptor ownership](lab/bench27/README.md)
- [bench28 · Wait for late completions before freeing memory](lab/bench28/README.md)
- [bench29 · Two outside owners, three pending frames, two release orders](lab/bench29/README.md)
- [bench30 · Unmodified S112 records with and without a model of the third bank](lab/bench30/README.md)
