name: Build APK
on: [push, workflow_dispatch]
jobs:
  build:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-java@v4
        with:
          distribution: temurin
          java-version: '17'
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - uses: gradle/actions/setup-gradle@v4
        with:
          gradle-version: '8.2.1'
      - name: Susun project Android
        run: python setup_android.py
      - name: Kunci versi ReportLab dan Pillow
        run: |
          python - <<'EOF'
          import pathlib, re, sys
          G = r'^([ \t]*)install([ \t(]+)(["\'])'
          found = False
          for f in pathlib.Path('.').rglob('*'):
              if not f.is_file():
                  continue
              if f.match('*.gradle') or f.match('*.gradle.kts'):
                  drop = G + r'pillow\b.*\n'
                  pat = G + r'reportlab\b[^"\'\n]*["\'](\)?)'
                  new = r'\1install\2\3reportlab==4.2.5\3\4' '\n' r'\1install\2\3pillow==9.2.0\3\4'
              elif f.match('requirements*.txt'):
                  drop = r'^pillow\b.*\n?'
                  pat = r'^reportlab\b.*'
                  new = 'reportlab==4.2.5\npillow==9.2.0'
              else:
                  continue
              text = f.read_text()
              if not re.search(pat, text, re.M | re.I):
                  continue
              text = re.sub(drop, '', text, flags=re.M | re.I)
              f.write_text(re.sub(pat, new, text, flags=re.M | re.I))
              print('Diubah:', f)
              found = True
          if not found:
              sys.exit('Baris reportlab tidak ditemukan')
          EOF
      - name: Build APK
        run: gradle assembleDebug
      - uses: actions/upload-artifact@v4
        with:
          name: VruzyPro-APK
          path: app/build/outputs/apk/debug/*.apk
