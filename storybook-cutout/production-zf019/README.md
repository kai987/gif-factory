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

## 完成版とバックアップを一緒に更新する

試作を確認したら、出力ファイル名を指定せずに次のコマンドを実行します。台本や音声だけを修正した場合は、保存済みの映像マスターを使います。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py --approve
```

絵や動作を変更した場合は、試作時と同じように `--rebuild-scenes` も指定してください。検査に合格すると完成版、時間情報、再生成した映像マスター、ルート直下の制作 ZIP が更新されます。通常の書き出しでは新しいファイル名が必要です。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py --rebuild-scenes --approve
.venv/bin/python storybook-cutout/production-zf019/verify.py
```

現在の保存内容を別の ZIP にまとめる場合は `backup.py my-backup.zip` を使います。ZIP を展開したら、新しいフォルダで冒頭の環境準備を行います。

## 日本語で再生する

[絵本プレーヤー](https://kai987.github.io/gif-factory/watch.html)で音声と日本語字幕を個別に選べます。日本語音声は Kokoro-82M の jf_alpha で合成しました。各ページの日本語の本文と見出しは `ja.json`、録音は `audio-ja/take-01.flac` から `take-07.flac` にあります。台本を変更した場合は、日本語訳と録音も確認します。FLAC の comment タグには日本語の本文から字幕用の改行を除いて記録します。

```sh
.venv/bin/python storybook-cutout/production-zf019/japanese.py japanese.mp4
```

日本語版も元の映像を使うため、中国語の文字が画面に残ります。日本語字幕はウェブプレーヤー用の別ファイルです。

## 画面の比率を選ぶ

`--preset` で横長の `landscape`（1920×1080）、縦長の `portrait`（1080×1920）、正方形の `square`（1080×1080）を選べます。絵と文字を一緒に縦横比を保って収め、余白に紙の色を使います。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py --preset portrait mobile.mp4
```

## 別の絵本を作る

同じフォルダの `template.json` を複製し、書名、映像マスター、フォント、各ページの本文と録音を指定します。パスは JSON ファイルからの相対パスです。任意のページ数に対応します。映像は 1 ページにつき 18 フレーム、6 fps で、1200×960 の中央に 1080×720 の絵を配置してください。表題と本文は書き出し時に合成されます。フォントは本文の全字形を含むものを選びます。専用の場面転換や最初の 2 ページの動作同期は『守株待兔』の標準書き出しで適用されます。

```sh
.venv/bin/python storybook-cutout/production-zf019/render.py --template storybook-cutout/production-zf019/template.json sample.mp4
```
