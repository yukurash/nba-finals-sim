# NEXT STEPS — 2026 NBA Finals Sim

優先度順のバックログ。現状：Spurs vs Knicks のシリーズをエージェント駆動で実走済み（Knicks 4–2 優勝、`web/data/series.json`）。

## High priority
- [ ] **審判エージェントを実発火させる**（設計・`prompts/referee.md` は用意済みだが未使用）。
  `engine/game.py` の終盤・接戦で「際どい笛/フレグラント疑い/レビュー」をフラグ → checkpoint に `ref_flag` を出し、オーケストレーターが referee エージェントを呼んで裁定（call/FT/ejection/説明）を `apply` する経路を追加。
- [ ] **試合後コメント**を各試合に追加（今はクラッチの選手発言のみ）。勝敗を受けてコーチ＋スター1名の短いquoteを `decisions`/`pbp` に記録し、Webのタイムライン末尾に表示。
- [ ] **オーケストレーションの自動化**。今は手動で1ターンずつ agent→write→engine を回している。`engine play` のチェックポイントをフックに、Claude Agent SDK か Workflow で「優勝までノンストップ」で回すドライバを用意（プラン受け渡しは引き続きファイル経由）。

## Medium priority
- [ ] **Web: シリーズ・スタッツ/リーダーズ ページ**。`web/app.js` にタブ追加：選手のシリーズ平均（PPG/RPG/APG/eFG）、MVPレース、チーム別 4ファクター。データは `series.json` の各 `box` から集計（サーバ不要）。
- [ ] **モンテカルロ優勝確率**。`engine/__main__.py` に `oddssim --n 500` を追加し、デフォルト/固定プランでシリーズをN回回して各チームの優勝確率・平均試合数を出力。
- [ ] **MVP式の再検討**（`engine/series.py:_finals_mvp`）。現状は pts+1.2reb+1.5ast/g で KAT 選出。勝敗寄与・クラッチ・試合数を加味して Brunson 等との比較を妥当化。

## Low priority / polish
- [ ] **分散とOT率の調整**。1000試合で OT率 ~1.2%（実NBA ~6%）と低め、稀に 147–159 の大味な試合。`engine/possession.py` の make 分散・終盤の競り合いモデルを微調整。
- [ ] **疲労の累積モデル**：シリーズを通したミニッツ負荷・連戦・移動を `modifiers` に反映（今は単発の rest/rust のみ）。
- [ ] **再現用ログ**：各試合の確定プラン＋decisionsを `state/` に保存し、同シードで完全リプレイできるように。
- [ ] **データ更新の仕組み**：`data/*.json` を最新スタッツで再生成するスクリプト（情報源URLは README に記載済み）。

## 参考
- 実行/検証コマンドと設計思想は `README.md`。
- Python は Azure 同梱 `python.exe`（3.13, venv無し）。背景サーバは1コール内で起動～利用する必要あり（メモリ参照）。
