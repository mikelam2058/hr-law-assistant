# HR 法規遵循助手

輸入人事問題，根據台灣勞動法規回答並附上條文原文。條文沒有答案時拒答，缺少關鍵資訊時反問。

這個專案想回答的問題是：**能不能從模型的「思考長度」看出它快要答錯了？** 評測會把思考長度和另外三種訊號放在一起比較。

## 運作方式

1. **檢索**：用字元 n-gram TF-IDF 找出 5 條最相關的條文，並把「特休」這類口語對應到法條用詞。
2. **回答**：Claude 只能根據這 5 條，選擇回答、反問或拒答。
3. **引文檢查**：程式逐字比對引文與原文，對不上就不顯示答案。這一步不靠模型自評。

引文檢查只能證明「這句話真的在法條裡」，不能證明模型的解讀正確。

## 目前結果

| 項目 | 結果 |
|---|---|
| 檢索 hit@5（基準） | 14/18 |
| 檢索 hit@5（加入同義詞） | 18/18 |
| 問答正確率與拒答訊號比較 | **尚未執行** |

- 同義詞是對照同一批題目加入的，所以 18/18 偏樂觀，需要用新題目驗證。
- 檢索分數分不開「有答案」和「沒答案」的題目：兩者最高分的範圍分別是 0.10～0.38 和 0.09～0.35，幾乎重疊。

## 題庫

共 24 題：14 題有明確答案、4 題應反問、6 題應拒答。拒答題包含陷阱，例如勞基法第 21 條提到基本工資，卻沒有寫金額。

## 執行

```bash
python -m venv .venv
.venv\Scripts\activate          # macOS / Linux：source .venv/bin/activate
pip install -r requirements.txt

python eval_retrieval.py        # 檢索評測，免費
python -m pytest                # 測試，免費
```

以下會呼叫 Claude API 並產生費用，要先登入：

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
python assistant.py "員工到職滿 1 年，特休有幾天？"
python evaluate.py run --samples 3
python evaluate.py report
```

## 限制

- 只收錄勞動基準法與勞工請假規則。性別平等工作法、勞工退休金條例等都不在內。
- 法規會修改。`python build_corpus.py --refresh` 可以重新抓取，更新後要重新核對題庫。
- 標準答案尚未經法律專業人士審核，題數也少，結果只能看方向。
- 本工具不能取代法律意見。

法規來源：[全國法規資料庫](https://law.moj.gov.tw/)。開發過程使用 Claude 協作。
