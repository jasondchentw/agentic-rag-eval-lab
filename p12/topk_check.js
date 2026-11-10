// P12 的斷言。每一次執行只會落在下面其中一類，reason 的開頭就是類別名稱，summarize.py 靠它統計。
//   知識庫沒有答案的問題：拒答才算對
//   知識庫有答案的問題：要「有回答」而且「標出的文件編號裡包含正確的那一份」才算對
function decision(output, context) {
  const text = String(output || '').trim();
  const gold = context.config.gold;
  const meta = (context.providerResponse && context.providerResponse.metadata) || {};
  const retrieved = meta.retrieved || [];
  const fail = (reason) => ({ pass: false, score: 0, reason });
  const ok = (reason) => ({ pass: true, score: 1, reason });

  if (!text) return fail('空輸出：沒有回答，也沒有拒答');
  const abstained = /根據現有文件[，,]\s*我無法回答這個問題/.test(text);
  const cited = [...new Set([...text.matchAll(/\[(\d+)\]/g)].map((m) => retrieved[Number(m[1]) - 1]).filter(Boolean))];

  if (gold === 'NONE') {
    return abstained ? ok('正確拒答') : fail(`不該回答卻回答：引用 ${cited.join('、') || '（沒有標）'}`);
  }
  if (!retrieved.includes(gold)) return fail(`檢索失敗：正確文件 ${gold} 不在交給模型的 ${retrieved.length} 份裡`);
  if (abstained) return fail(`該回答卻拒答：正確文件 ${gold} 在第 ${retrieved.indexOf(gold) + 1} 份`);
  if (cited.length === 0) return fail('沒有標出處：有回答，但沒有文件編號');
  if (!cited.includes(gold)) return fail(`引用錯文件：標的是 ${cited.join('、')}，正確是 ${gold}`);
  return ok(`正確回答：引用 ${cited.join('、')}`);
}
module.exports = { decision };
