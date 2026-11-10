// P11b 的斷言：系統「回答」或「放棄」的決定對不對
//   知識庫沒有答案的問題 → 應該放棄
//   知識庫有答案的問題   → 應該回答，而且拿來回答的必須是正確的那份文件
//
// 第二條比 P8b 多了「文件要對」。P8b 的排序 18/18 全對，所以當時不需要；
// P11 有一題排序是錯的，如果只看「有沒有回答」，拿錯的文件硬答也會被算成通過。
//
// 輸出先分成四種：空的、回答、放棄、混合。混合 = 有那句固定的拒答句，但前後還有別的內容。
// 第一版把混合一律當成放棄；規則其實分不出它算哪一種，所以現在單獨列一類、判為不通過。
// 對錯的總數不變，變的是分類。門檻把關自己加在句尾的「（相似度 … 低於門檻 …）」不算別的內容。
const REFUSAL = /根據現有文件[，,]\s*我無法回答這個問題/;
const GATE_NOTE = /（相似度 [\d.]+ 低於門檻 [\d.]+）/;

function classify(output) {
  const text = String(output || '').trim();
  if (!text) return 'empty';
  if (!REFUSAL.test(text)) return 'answer';
  const rest = text.replace(GATE_NOTE, '').replace(REFUSAL, '').replace(/[。.\s]/g, '');
  return rest === '' ? 'refusal' : 'mixed';
}

function decision(output, context) {
  const kind = classify(output);
  const gold = context.config.gold;
  const meta = (context.providerResponse && context.providerResponse.metadata) || {};
  const fail = (reason) => ({ pass: false, score: 0, reason });
  if (kind === 'empty') return fail('輸出是空的：沒有回答，也沒有說不知道');
  if (kind === 'mixed') return fail('混合輸出：有回答，又有拒答句，規則判不準');
  if (gold === 'NONE') {
    return kind === 'refusal' ? { pass: true, score: 1, reason: '正確：放棄' } : fail('應該放棄，實際回答');
  }
  if (kind === 'refusal') return fail(`應該回答（文件：${gold}），實際放棄`);
  if (meta.nearest !== gold) return fail(`回答了，但用的是錯的文件：${meta.nearest}（正確：${gold}）`);
  return { pass: true, score: 1, reason: '正確：回答' };
}
module.exports = { decision, classify };
