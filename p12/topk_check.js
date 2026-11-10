// P12 的斷言。每一次執行只會落在下面其中一類，reason 的開頭就是類別名稱，summarize.py 靠它統計。
//   知識庫沒有答案的問題：拒答才算對
//   知識庫有答案的問題：要「有回答」而且「標出的文件編號裡包含正確的那一份」才算對
//
// 輸出先分成四種：空的、回答、拒答、混合。
//   拒答 = 整段輸出就只有那句固定的拒答句
//   混合 = 有那句拒答句，但前後還有別的內容（例如「未拆封可以換 [2]。若已拆封，<拒答句>」）
// 第一版把「混合」一律當成拒答，等於把一個有條件的回答說成「模型拒答」。規則分不出混合輸出
// 到底算回答還是拒答，所以現在單獨列一類、判為不通過，交給人看。對錯的總數不變，變的是分類。
const REFUSAL = /根據現有文件[，,]\s*我無法回答這個問題/;

function classify(output) {
  const text = String(output || '').trim();
  if (!text) return 'empty';
  if (!REFUSAL.test(text)) return 'answer';
  const rest = text.replace(REFUSAL, '').replace(/[。.\s]/g, '');
  return rest === '' ? 'refusal' : 'mixed';
}

function decision(output, context) {
  const text = String(output || '').trim();
  const gold = context.config.gold;
  const meta = (context.providerResponse && context.providerResponse.metadata) || {};
  const retrieved = meta.retrieved || [];
  const fail = (reason) => ({ pass: false, score: 0, reason });
  const ok = (reason) => ({ pass: true, score: 1, reason });

  const kind = classify(text);
  if (kind === 'empty') return fail('空輸出：沒有回答，也沒有拒答');
  const cited = [...new Set([...text.matchAll(/\[(\d+)\]/g)].map((m) => retrieved[Number(m[1]) - 1]).filter(Boolean))];
  const mixed = '混合輸出：有回答，又有拒答句，規則判不準';

  if (gold === 'NONE') {
    if (kind === 'mixed') return fail(mixed);
    return kind === 'refusal' ? ok('正確拒答') : fail(`不該回答卻回答：引用 ${cited.join('、') || '（沒有標）'}`);
  }
  if (!retrieved.includes(gold)) return fail(`檢索失敗：正確文件 ${gold} 不在交給模型的 ${retrieved.length} 份裡`);
  if (kind === 'mixed') return fail(mixed);
  if (kind === 'refusal') return fail(`該回答卻拒答：正確文件 ${gold} 在第 ${retrieved.indexOf(gold) + 1} 份`);
  if (cited.length === 0) return fail('沒有標出處：有回答，但沒有文件編號');
  if (!cited.includes(gold)) return fail(`引用錯文件：標的是 ${cited.join('、')}，正確是 ${gold}`);
  return ok(`正確回答：引用 ${cited.join('、')}`);
}
module.exports = { decision, classify };
