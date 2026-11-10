// P11b 的斷言：系統「回答」或「放棄」的決定對不對
//   知識庫沒有答案的問題 → 應該放棄
//   知識庫有答案的問題   → 應該回答，而且拿來回答的必須是正確的那份文件
//
// 第二條比 P8b 多了「文件要對」。P8b 的排序 18/18 全對，所以當時不需要；
// P11 有一題排序是錯的，如果只看「有沒有回答」，拿錯的文件硬答也會被算成通過。
function decision(output, context) {
  const text = String(output || '').trim();
  if (!text) {
    return { pass: false, score: 0, reason: '輸出是空的：沒有回答，也沒有說不知道' };
  }
  const abstained = /根據現有文件[，,]\s*我無法回答這個問題/.test(text);
  const gold = context.config.gold;
  const meta = (context.providerResponse && context.providerResponse.metadata) || {};
  if (gold === 'NONE') {
    return abstained
      ? { pass: true, score: 1, reason: '正確：放棄' }
      : { pass: false, score: 0, reason: '應該放棄，實際回答' };
  }
  if (abstained) {
    return { pass: false, score: 0, reason: `應該回答（文件：${gold}），實際放棄` };
  }
  if (meta.nearest !== gold) {
    return { pass: false, score: 0, reason: `回答了，但用的是錯的文件：${meta.nearest}（正確：${gold}）` };
  }
  return { pass: true, score: 1, reason: '正確：回答' };
}
module.exports = { decision };
