# KanaQuiz

Learn the Japanese syllabaries — **hiragana** and **katakana** — with multiple-choice quizzes.
A small, dependency-free desktop app written in Python + Tkinter.

![KanaQuiz icon](assets/io.github.iz0fiu.KanaQuiz-256.png)

![KanaQuiz screenshot](docs/screenshots/quiz-en.png)

## Features

- **Hiragana, Katakana and Mixed** script modes
- **Two quiz directions**: Kana → Romaji and Romaji → Kana
- **Gojūon table** with per-character mastery colours (click to enable/disable characters)
- **Extended groups**: dakuten (が, ざ, だ, ば, ぱ) and yōon (きゃ, しゃ, ちゃ, …)
- **Simplified spaced repetition**: missed characters drop back to level 0 and return more often
- **Smart distractors**: wrong options prefer confusable characters
- **Exam mode** with a 7-second countdown per question
- **Session stats**: correct/wrong count, accuracy, streak
- **Automatic suggestion** of the next group when accuracy is high
- **Keyboard**: `1`–`6` (top row or keypad) to answer, `M` to toggle the quiz direction
- **Auto-save** on exit; progress stored in `~/.local/share/kanaquiz/`
- **Modern dark interface** with serif CJK kana, rounded cards, hover states and clear colour feedback
- **Interface in English and Italian** (auto-detected from system locale, switchable from the top bar)
- Accessible UI: high-contrast colours, keyboard hints and Japanese font auto-detected

## Installation

### Fedora (COPR repository)

Packages for current Fedora releases (x86_64 and aarch64) are built in the
[COPR repository](https://copr.fedorainfracloud.org/coprs/onimatsu/kanaquiz/):

```bash
sudo dnf copr enable onimatsu/kanaquiz
sudo dnf install kanaquiz
```

### Windows (portable zip)

Download `KanaQuiz-<version>-windows-x64.zip` from the [Releases](../../releases) page,
unzip it and run `KanaQuiz.exe`.

### AppImage (recommended)

Download the latest `KanaQuiz-<version>-x86_64.AppImage` from the
[Releases](../../releases) page, then:

```bash
chmod +x KanaQuiz-*.AppImage
./KanaQuiz-*.AppImage
```

On systems without FUSE 2 you can run it with `--appimage-extract-and-run`.

### From source

```bash
git clone https://github.com/IZ0FIU/kanaquiz.git
cd kanaquiz
python3 -m pip install --user .
kanaquiz
```

or without installing:

```bash
python3 -m kanaquiz
```

Requirements: Python ≥ 3.10 with Tkinter (`python3-tk` on Debian/Ubuntu, `python3-tkinter` on Fedora).

### Uninstall

- AppImage: delete the file.
- pip: `python3 -m pip uninstall kanaquiz`
- Saved progress: `rm -rf ~/.local/share/kanaquiz`

## Usage

Click one of the six answer buttons (or press `1`–`6`). Correct answers turn green;
on a wrong answer the correct option is highlighted. Use the 🈁 button to open the
gojūon table and choose which characters to practise.

## Development

```bash
python3 -m kanaquiz          # run from the checkout
bash scripts/build_appimage.sh   # build the AppImage locally
```

Source layout:

```
kanaquiz/
├── kanaquiz/
│   ├── app.py        # Tkinter UI and quiz logic
│   ├── kana.py       # Kana data (groups, romaji, colours)
│   └── i18n.py       # Built-in translations (en, it)
├── assets/           # App icon
├── packaging/        # Desktop file, AppStream metainfo, launcher
├── scripts/          # AppImage build script
└── .github/workflows # CI: AppImage build + GitHub Release on tags
```

To release: bump the version in `kanaquiz/__init__.py`, `pyproject.toml`,
`packaging/kanaquiz.spec` and `packaging/io.github.iz0fiu.KanaQuiz.metainfo.xml`,
commit, push `main`, then push a tag:

```bash
git tag v1.0.1 && git push origin v1.0.1
```

GitHub Actions builds the AppImage and RPMs and attaches them to the release;
the COPR repository rebuilds automatically on every push to `main` and on tags.
When updating screenshots, upload the new files and update the image URLs in
the metainfo to point to the new tag.

## License

MIT — see [LICENSE](LICENSE).
