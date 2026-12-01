# 『守株待兔』J 音色版の編集と書き出し

完成版は `storybook-cutout/output-narrated-zf019/shou-zhu-dai-tu.mp4` です。7ページ、1200 × 960、6 fps。各ページはナレーションの発声終了から0.5秒後に終わります。

以下のコマンドは、作業フォルダでも、ZIPを展開したフォルダでも、`storybook-cutout` が見える階層から実行できます。

## 準備

Python 3.12 と、端末から呼び出せる FFmpeg（libx264、AAC）および ffprobe を用意します。macOS／Linux での例です。Windows では `.venv/bin/python` を `.venv\Scripts\python.exe` に読み替えます。

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r storybook-cutout/production-zf019/requirements.txt
```

## MP4 を書き出す

保存済みの映像マスターと各ページの音声を使うときは、出力先に新しいファイル名を指定します。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py reexport.mp4
```

絵や動作を編集した場合は、下のコマンドで剪紙素材から描き直して書き出します。素材は `storybook-cutout/assets/`、動きは同じ階層の `render_*.py`、書名と字幕の配置は制作ディレクトリの `layout.py` にあります。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py --rebuild-scenes edited.mp4
```

## 台本を直して1ページだけ再収録する

7ページの字幕と読み上げは `storybook-cutout/story.py` の `BOOK_CAPTIONS` を参照します。各行の2番目の文字列が本文です。

たとえば第4ページの本文を書き換えたら、次のコマンドで同じ J 音色（Kokoro 普通話女声 `zf_019`）を使ってそのページの WAV を更新し、動画を書き出します。音声合成の追加ライブラリは初回にインストールします。

```sh
.venv/bin/python -m pip install -r storybook-cutout/production-zf019/requirements-voice.txt
.venv/bin/python storybook-cutout/production-zf019/narrate.py --page 4
.venv/bin/python storybook-cutout/production-zf019/render.py revised.mp4
```

合成の初回に Kokoro-82M-v1.1-zh（約327 MB）がダウンロードされます。音色ファイルは同梱しています。モデルをキャッシュした後は `HF_HUB_OFFLINE=1` を設定するとオフラインで合成できます。保存済みWAVを使う書き出しには、Pythonの描画用ライブラリとFFmpeg一式で足ります。

音声は `storybook-cutout/production-zf019/audio/take-01.wav` から `take-07.wav` にあります。同梱音声と再合成した音声には台本が記録され、字幕と食い違うと書き出し時にページ番号が表示されます。別途録音したWAVも差し替えられます。台本情報のない録音は、読み上げ内容を耳で確認してください。

短い文のページでは、元の18枚の絵をすべて見せるため、発声前に少し長めに動作を見せます。書き出しのたびにWAVから時間を測ります。`timing.json` は同梱の完成版を制作した時の記録です。

## 制作バックアップを更新する

新しい完成版を確定したら、上記の完成版パスに保存し、以下を実行します。現在の台本、素材、WAV、制作スクリプトと完成版をまとめ、新しいZIPの検査後に同名のバックアップを更新します。別名で残すときは、コマンドの末尾にZIPの出力パスを指定します。

```sh
.venv/bin/python storybook-cutout/production-zf019/backup.py
```
