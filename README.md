# NoticeDiff

A local web app that compares two campus timetable screenshots and shows changes for one section. It surfaces unreadable and missing fields instead of guessing. The screenshots are read by a local Tesseract process on your computer, kept in memory, and never sent to a third-party API. No account required.

## Quickstart
- Install Python 3.10 or newer. The example and text modes use only its standard library.
- For image mode, install Tesseract OCR with the English language pack and put it on PATH. Run `tesseract --version` to confirm. The app still works for pasted rows if it isn't installed.
- Run `python noticediff.py` (on Windows use `py noticediff.py` if needed) and open http://127.0.0.1:8765.
- Click **Load clear example** or **Load cropped example**. To test image mode, upload the bundled samples from the two file fields; allow image reading to finish, review the two drafts, and press **Compare** with Section A.

## Expected
- Clear: CS301 time moves from 14:00 to 15:00 and room from Lab 2 to Lab 4. CS305 remains unchanged. Section B is ignored.
- Cropped: CS301 time moves but room is unverified. No previous room is carried forward.
- Reordered rows are not changes; a row missing on either side is flagged for review, not called an addition/cancellation.

## Supported input and limitations
One meeting per course per section; repeated course codes within a section are flagged. One line per meeting, e.g. `CS301 A Tue 14:00 Lab 2`. Rows need an alphanumeric course code, section, abbreviated weekday, and 24-hour time. Location is either Lab or Room followed by a number. Format is English; generic images, complex table layouts, different room formats, and handwriting are outside this MVP. OCR can misread plausible text, so compare the editable drafts with their sources. This is not a universal timetable parser.

## Tests
`python noticediff.py --test` tests section isolation, reordered rows, crop, absent rows, duplicate ambiguity, bad time, empty section and invalid image. `python test_web.py` runs a localhost HTTP smoke test through the same page and OCR/API endpoints, with the included three fictional PNG screenshots. All schedule examples are synthetic.

## Provenance and demo

Created for Cosmo Hacks 2026, College/University division. The project was developed with AI coding assistance; Haric Bravlin selected the project direction and steered the demo and submission. The live recording uses fictional text examples. The local Tesseract screenshot OCR path was separately exercised through the HTTP integration tests. No real student data is included.

The prototype passed eight logic tests and the localhost integration test with the bundled synthetic PNGs.
