// P13 的三項檢查，都在執行之前寫好。
//   decision         和 P12 完全相同：有沒有回答、出處對不對
//   language         不夾帶產品名稱以外的英文，不出現常見的簡體專用字（P12 事後補的那兩項，這次是事前定好）
//   singleParagraph  輸出只有一段、沒有換行。提示要求「一到兩句」，P12 漏出思考過程的 3 筆都有換行。
//                    這一項和 guard 用的規則無關，所以能看出 guard 漏掉的東西（例如用中文寫的思考過程）
const { decision } = require('../p12/topk_check.js');

const ALLOW = new Set(['api', 'visa', 'mastercard']);
const SIMPLIFIED = new Set([...'购买请据们这为个时间过还没对说应无题现关让给发电邮单号码设结费运门务处级总经营业专页录']);

function language(output) {
  const text = String(output || '');
  const english = (text.match(/[A-Za-z]{3,}/g) || []).filter((w) => !ALLOW.has(w.toLowerCase()));
  const simplified = [...new Set([...text].filter((c) => SIMPLIFIED.has(c)))];
  const pass = english.length === 0 && simplified.length === 0;
  const parts = [];
  if (english.length) parts.push(`夾帶英文 ${english.length} 個單字`);
  if (simplified.length) parts.push(`簡體字 ${simplified.join('')}`);
  return { pass, score: pass ? 1 : 0, reason: pass ? '語言乾淨' : parts.join('；') };
}

function singleParagraph(output) {
  const lines = String(output || '').trim().split(/\n+/).filter((l) => l.trim());
  const pass = lines.length <= 1;
  return { pass, score: pass ? 1 : 0, reason: pass ? '只有一段' : `有 ${lines.length} 段` };
}

module.exports = { decision, language, singleParagraph };
