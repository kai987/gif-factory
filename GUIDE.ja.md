# GIF ファクトリー 制作ガイド

[ホーム](README.md) · [简体中文](GUIDE.md) · [スタイル一覧](styles/README.ja.md) · [作品ギャラリー](https://kai987.github.io/gif-factory/gallery-ja-1.html)

## 最初の 1 点を作る

画像生成とスクリプト実行に対応した Codex で、次のように依頼します。

> https://github.com/kai987/gif-factory から GIF ファクトリーをインストールしてください。

参考画像を添えて、用途、画風、動作、文字、点数を指定します。まず 1 点を確認し、動きの速さや文字の大きさが決まったら同じ条件でシリーズを作ります。

> $pixel-gif-sticker-pack で、この犬がお辞儀するスタンプを 1 点作ってください。写真の毛並みを残し、最後に「ありがとう」と表示してください。

## 絵と動きを決める

ドット絵は輪郭をマス目に合わせ、拡大しても境界を保ちます。イラストでは線と衣装の細部を、人物写真やペットでは表情や毛並みを確認します。元の画像が小さい場合は、顔や輪郭が鮮明な写真を用意します。

まばたきやうなずきには、同じポーズに小さな変化を付けます。走る、跳ぶ、振り向くといった動作には途中の姿勢も用意します。手足の位置や接地する瞬間を決め、輪郭が飛ぶところには中間の絵を足します。ループの場合は終わりから先頭に戻る瞬間も確認します。

## 用途ごとの作り方

- **スタンプ**は小さな表示でも顔と文字が読めるようにします。シリーズでは余白と文字の位置もそろえます。
- **レンチキュラーカード**には角度の近い画像を 2 枚使います。目、鼻、あごを合わせてから、左右に傾けたときの切り替わりを確認します。片方の輪郭が切れている場合は、先に素材を差し替えます。
- **動くポスター**では文字を人物の動きに合わせたり、背景と文字を一緒に動かして印刷物の質感を出したりできます。主役が読み取れる時間を取ります。
- **ブランド動画**では商品の見せ方を先に決め、マスコットの動き、背景、文字、音をタイムラインに配置します。[パン屋の制作例](examples/brand-films/manman-bakery/README.md)
- **動く絵本**では、画面を固定して 1 ページにひとつの動作を描きます。ナレーションに合わせてページの長さを調整し、次の場面につながる姿勢を確認します。[『守株待兔』の再生と選択](https://kai987.github.io/gif-factory/watch.html) · [編集と書き出し](storybook-cutout/production-zf019/README.md)

## スクリプトから書き出す

Python 3、Pillow、動画プレビュー用に libx264 対応の FFmpeg を用意します。作業フォルダ直下で、入力ファイルとフォントのパスを実際のものに置き換えて実行してください。

```sh
python3 scripts/export_pack.py manifest.json build --font /path/to/font.ttf --preview
python3 scripts/export_keyframes.py actions.json build-actions --font /path/to/font.ttf --preview
python3 scripts/export_pixel_actions.py examples/pixel-actions/action-example.json build-pixel-actions --font /path/to/font.ttf
```

順に、小さな動き、連続したポーズ、ドット絵の動作を書き出します。軽量版の例示素材は[プロジェクト全体](https://github.com/kai987/gif-factory/archive/refs/heads/main.zip)から入手できます。入力仕様は[マニフェスト](references/manifest.md)と[連続ポーズ](references/keyframes.md)を参照してください。

## 仕上がりの確認

書き出した GIF を原寸と実際の表示サイズで再生します。顔や文字の揺れ、透過部分の縁、見切れ、ループのつなぎ目を確認し、直したら同じファイルを再検査します。枚数、時間、画像サイズなどの自動チェックに加え、表情や動きは目で確かめます。
