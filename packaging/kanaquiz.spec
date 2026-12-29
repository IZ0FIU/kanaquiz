Name:           kanaquiz
Version:        1.1.1
Release:        1%{?dist}
Summary:        Learn hiragana and katakana with quizzes

License:        MIT
URL:            https://github.com/IZ0FIU/kanaquiz
Source0:        %{url}/archive/refs/tags/v%{version}.tar.gz#/%{name}-%{version}.tar.gz

BuildArch:      noarch
BuildRequires:  python3-devel
BuildRequires:  pyproject-rpm-macros
BuildRequires:  python3-setuptools
BuildRequires:  python3-pip
BuildRequires:  desktop-file-utils
BuildRequires:  libappstream-glib

Requires:       python3-tkinter

%description
KanaQuiz helps you learn the Japanese syllabaries, hiragana and katakana,
through multiple-choice quizzes. It includes hiragana, katakana and mixed
script modes, two quiz directions, a gojūon table with mastery colours,
dakuten and yōon groups, simplified spaced repetition, an exam mode with
timer and a bilingual (English/Italian) interface.

%prep
%autosetup

%build
%pyproject_wheel

%install
%pyproject_install
%pyproject_save_files 'kanaquiz*'

install -Dpm0644 packaging/io.github.iz0fiu.KanaQuiz.desktop \
    %{buildroot}%{_datadir}/applications/io.github.iz0fiu.KanaQuiz.desktop
install -Dpm0644 packaging/io.github.iz0fiu.KanaQuiz.metainfo.xml \
    %{buildroot}%{_metainfodir}/io.github.iz0fiu.KanaQuiz.metainfo.xml
install -Dpm0644 assets/io.github.iz0fiu.KanaQuiz-256.png \
    %{buildroot}%{_datadir}/icons/hicolor/256x256/apps/io.github.iz0fiu.KanaQuiz.png

%check
desktop-file-validate %{buildroot}%{_datadir}/applications/io.github.iz0fiu.KanaQuiz.desktop
appstream-util validate-relax --nonet %{buildroot}%{_metainfodir}/io.github.iz0fiu.KanaQuiz.metainfo.xml

%files -f %{pyproject_files}
%license LICENSE
%doc README.md
%{_bindir}/kanaquiz
%{_datadir}/applications/io.github.iz0fiu.KanaQuiz.desktop
%{_metainfodir}/io.github.iz0fiu.KanaQuiz.metainfo.xml
%{_datadir}/icons/hicolor/256x256/apps/io.github.iz0fiu.KanaQuiz.png

%changelog
* Tue Dec 29 2026 IZ0FIU - 1.1.1-1
- Fix HiDPI font scaling (Tk 8.6 / Xft.dpi) and enlarge answer buttons and controls

* Tue Dec 29 2026 IZ0FIU - 1.1.0-1
- New dark interface with serif kana and redesigned controls

* Mon Dec 28 2026 IZ0FIU - 1.0.2-1
- Use lowercase application ID io.github.iz0fiu.KanaQuiz

* Mon Dec 28 2026 IZ0FIU - 1.0.1-1
- Add AppStream screenshots (English and Italian)

* Mon Dec 28 2026 IZ0FIU - 1.0.0-1
- Initial package
