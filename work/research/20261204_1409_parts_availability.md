# 追加した部品の入手性（検索結果のみ）

調べた日：2026-12-04。方法：ウェブ検索の結果に出た要約だけ。販売店のページそのものは開いていない（自動取得を拒否されるため）。
**すべて「未」（裏取りできていない値）。** ページの日付が分からないものが多く、発注前に確かめる必要がある。

| 部品 | 見つかった掲載 | 内容 |
|---|---|---|
| TI SN74LVC2G157DCUR（U8） | Digi-Key 日本（製品ページ 441001、441000） | 「在庫切れ、取り寄せ可、標準納期 12 週」の表示。同じ IC の小巻き品 SN74LVC2G157DCUT（ページ 1592281）の掲載あり（在庫数は読み取れず）。LCSC：在庫 121。Farnell 日本にあるのは別の形（DCTR、SSOP-8）で、フットプリントが違う |
| TI SN74LVC2G34DCKR（U15） | RS 日本（品番 662-8966）、Digi-Key 日本（ページ 486433） | RS：1 袋 5 個で 193円（税抜）、国内在庫 40（入荷予定の日付が 2026-04-17 で、古い表示の可能性）。Digi-Key 日本：「在庫切れ、取り寄せ可、標準納期 12 週」。代替として他社品（Diodes：在庫 16,222・33円、onsemi：在庫 51,776・17円）が挙がっている |
| TI SN74LVC1G17DCKR（U16） | Digi-Key 日本（ページ 389053、389052）、RS 日本（品番 662-8742） | Digi-Key 日本の TI 品：標準納期 12 週の表示（在庫数は読み取れず）。同名の UMW 製（別メーカーの互換品）：在庫 2,980、1 個 27円。RS 日本：小巻き品 SN74LVC1G17DCKT が 5 個で 757.9円（税込）、国内在庫 55 |
| Würth 9774030243R（H5、H6） | RS（英国 176-8284、豪州、NZ など） | M2 用、鋼、表面実装。英国で 10 個のとき 1 個 £0.855、在庫 1,150 の表示。日本の RS、Digi-Key、Mouser のページは検索に出なかった |
| Molex 67910-5700（J1 の候補） | Octopart、Arrow、element14、TestEquity | 1 個 約 $1.6〜2.0、生産中の表示。TestEquity と onlinecomponents は 350 個単位。日本の販売店（Digi-Key 日本、Mouser 日本、チップワンストップ）のページは検索に出なかった |

## 設計への影響

- TI のロジック IC 3 種は、Digi-Key 日本で「取り寄せ」の表示があった。品番の末尾が T の小巻き品（同じ IC、同じ形）か、RS 日本の在庫を当たる。
- 他社の同等品（Diodes、onsemi、Nexperia など）に替える場合は、**電源がないとき入力を切り離す機能（Ioff）があること**と足の並びを、データシートの図で確かめてから使う（7章の回り込み防止は、この機能に頼っている）。同等品のデータシートは、まだ見ていない。
- スペーサーとモデムソケットは、国内の販売店の掲載を確認できていない。モデムソケットは、国内在庫の表示があった JAE MM60-52B1-E1-R650（RS 日本、850円、在庫 25）が第一候補になる。

## 検索に使った語と、結果のページ

- 「SN74LVC2G157DCUR 在庫 価格 Digi-Key 日本 OR Mouser 日本 OR マルツ」：https://www.digikey.jp/en/products/detail/texas-instruments/SN74LVC2G157DCUR/441001 、https://www.digikey.jp/en/products/detail/texas-instruments/SN74LVC2G157DCUT/1592281 、https://jp.farnell.com/texas-instruments/sn74lvc2g157dctr/ic-data-selector-mux-smd-ssop8/dp/3121123
- 「SN74LVC2G34DCKR SN74LVC1G17DCKR 在庫 価格 秋月電子 OR マルツ OR Digi-Key 日本」：https://www.digikey.jp/en/products/detail/texas-instruments/SN74LVC2G34DCKR/486433 、https://jp.rs-online.com/web/p/buffers/6628966
- 「SN74LVC1G17DCKR 在庫 価格 Digi-Key 日本 OR RSコンポーネンツ OR マルツ OR 秋月電子」：https://www.digikey.jp/en/products/detail/texas-instruments/SN74LVC1G17DCKR/389053 、https://www.digikey.jp/en/products/detail/umw/SN74LVC1G17DCKR/24890939 、https://jp.rs-online.com/web/p/buffers/6628742
- 「Würth 9774030243R WA-SMSI M2 SMT spacer 在庫 価格 Digi-Key OR Mouser OR RS」：https://uk.rs-online.com/web/p/pcb-spacers/1768284
- 「Molex 67910-5700 mini PCI Express connector 5.6mm 在庫 価格 Digi-Key OR Mouser OR チップワンストップ」：https://octopart.com/part/molex/67910-5700 、https://www.arrow.com/en/products/67910-5700/molex 、https://www.testequity.com/product/10195118-67910-5700

マルツ、秋月電子、Mouser 日本、チップワンストップの掲載は、どの検索にも出なかった。
