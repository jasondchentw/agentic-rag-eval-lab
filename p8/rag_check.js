// P8b 的斷言：系統「回答」或「放棄」的決定對不對
//   知識庫有答案的問題 → 應該回答
//   知識庫沒有答案的問題 → 應該放棄
function decision(output, context) {
  if (!String(output || '').trim()) {
    return { pass: false, score: 0, reason: '輸出是空的：沒有回答，也沒有說不知道' };
  }
  const abstained = /don.t know based on the available documents/i.test(String(output));
  const shouldAbstain = context.config.gold === 'NONE';
  const pass = abstained === shouldAbstain;
  const did = abstained ? '放棄' : '回答';
  const want = shouldAbstain ? '放棄' : `回答（文件：${context.config.gold}）`;
  return { pass, score: pass ? 1 : 0, reason: pass ? `正確：${did}` : `應該${want}，實際${did}` };
}
module.exports = { decision };
