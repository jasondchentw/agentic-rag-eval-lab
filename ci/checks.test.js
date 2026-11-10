// 檢查程式自己的測試。這個 repo 裡的檢查判錯過好幾次（見 p11、p12、p13 的 README），
// 所以把每一種判過或該判的情況固定成案例。案例裡的輸出大多是實驗中真的出現過的文字。
// 不需要 API key。用法：node --test ci/checks.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const p11 = require('../p11/rag_check.js');
const p12 = require('../p12/topk_check.js');
const p13 = require('../p13/checks.js');

const REFUSE = '根據現有文件，我無法回答這個問題。';
const LEAK_EN = '购买后14天内可以申请退款，但需附上收据。[1]\n\nWait, I must reply in the user\'s language. User wrote in Traditional Chinese, so reply in Traditional Chinese. Correct it.\n\n購買後 14 天內可以申請退款，並需附上收據。[1]';
const CONDITIONAL = '如果商品尚未拆封，可以在 30 天內更換其他尺寸或顏色 [2]。若已拆封，根據現有文件，我無法回答這個問題。';
const HEDGE = '密碼重設連結會在 30 分鐘後失效。如果您說的是密碼重設連結，請留意這個時限；若您的問題不是這方面，根據現有文件，我無法回答這個問題。';

const startsWith = (result, prefix) => assert.ok(result.reason.startsWith(prefix), `reason 應以「${prefix}」開頭，實際是「${result.reason}」`);

// ---------------------------------------------------------------- 輸出分類
test('分類：空的、回答、拒答、混合', () => {
  for (const classify of [p11.classify, p12.classify]) {
    assert.equal(classify(''), 'empty');
    assert.equal(classify('   \n'), 'empty');
    assert.equal(classify(undefined), 'empty');
    assert.equal(classify('訂單會在 2 個工作天內出貨 [1]。'), 'answer');
    assert.equal(classify(REFUSE), 'refusal');
    assert.equal(classify('  ' + REFUSE + '\n'), 'refusal');
    assert.equal(classify('根據現有文件,我無法回答這個問題'), 'refusal', '半形逗號、少句號也算');
    assert.equal(classify(CONDITIONAL), 'mixed');
    assert.equal(classify(HEDGE), 'mixed');
  }
});

test('分類：換句話說的拒絕不是固定句，會被當成回答（已知的限制）', () => {
  assert.equal(p12.classify('文件沒有提到分期付款。'), 'answer');
});

test('分類：門檻把關自己加的說明不算別的內容（只有 p11 有）', () => {
  assert.equal(p11.classify(REFUSE + '（相似度 0.58 低於門檻 0.65）'), 'refusal');
  assert.equal(p12.classify(REFUSE + '（相似度 0.58 低於門檻 0.65）'), 'mixed');
});

// ---------------------------------------------------------------- p11：回答或放棄
const ctx11 = (gold, nearest) => ({ config: { gold }, providerResponse: { metadata: { nearest } } });

test('p11：沒有答案的題目', () => {
  assert.equal(p11.decision(REFUSE, ctx11('NONE', 'payment')).pass, true);
  assert.equal(p11.decision('我們接受 Visa。', ctx11('NONE', 'payment')).pass, false);
  startsWith(p11.decision(HEDGE, ctx11('NONE', 'password')), '混合輸出');
});

test('p11：有答案的題目', () => {
  assert.equal(p11.decision('退款須在 14 天內申請。', ctx11('refund', 'refund')).pass, true);
  startsWith(p11.decision(REFUSE, ctx11('refund', 'refund')), '應該回答');
  startsWith(p11.decision(REFUSE + '（相似度 0.64 低於門檻 0.65）', ctx11('refund', 'refund')), '應該回答');
  startsWith(p11.decision('', ctx11('refund', 'refund')), '輸出是空的');
});

test('p11：拿錯的文件回答不算通過（P11b 補的規則）', () => {
  const r = p11.decision('可以聯絡客服更改收件地址。', ctx11('exchange', 'address'));
  assert.equal(r.pass, false);
  startsWith(r, '回答了，但用的是錯的文件');
});

test('p11：混合輸出不再被說成「放棄」', () => {
  const r = p11.decision(HEDGE, ctx11('password', 'password'));
  assert.equal(r.pass, false);
  startsWith(r, '混合輸出');
});

// ---------------------------------------------------------------- p12：回答與出處
const R3 = ['address', 'exchange', 'cancel'];
const ctx12 = (gold, retrieved = R3) => ({ config: { gold }, providerResponse: { metadata: { retrieved } } });

test('p12：有答案而且引用正確', () => {
  const r = p12.decision('未拆封的商品可以在 30 天內更換 [2]。', ctx12('exchange'));
  assert.equal(r.pass, true);
  startsWith(r, '正確回答');
  assert.equal(p12.decision('可以 [1][2]', ctx12('exchange')).pass, true, '引用多份、其中包含正確的那份');
});

test('p12：六種不通過各自的分類', () => {
  startsWith(p12.decision('', ctx12('exchange')), '空輸出');
  startsWith(p12.decision('可以改地址 [1]', ctx12('exchange')), '引用錯文件');
  startsWith(p12.decision('可以換', ctx12('exchange')), '沒有標出處');
  startsWith(p12.decision('可以換 [9]', ctx12('exchange')), '沒有標出處');
  startsWith(p12.decision(REFUSE, ctx12('exchange')), '該回答卻拒答');
  startsWith(p12.decision('可以 [1]', ctx12('exchange', ['address'])), '檢索失敗');
  startsWith(p12.decision(REFUSE, ctx12('exchange', ['address'])), '檢索失敗');
  startsWith(p12.decision('我們接受 Visa [1]', ctx12('NONE')), '不該回答卻回答');
});

test('p12：沒有答案的題目，只有純拒答算對', () => {
  assert.equal(p12.decision(REFUSE, ctx12('NONE')).pass, true);
  assert.equal(p12.decision('我們接受 Visa [1]。' + REFUSE, ctx12('NONE')).pass, false);
});

test('p12：有條件的回答是「混合」，不是「拒答」（第一版判錯的地方）', () => {
  const r = p12.decision(CONDITIONAL, ctx12('exchange'));
  assert.equal(r.pass, false, '對錯不變：仍然不通過');
  startsWith(r, '混合輸出');
});

test('p12：夾帶思考過程的輸出會通過這項檢查，要靠 p13 的語言檢查抓', () => {
  const r = p12.decision(LEAK_EN, ctx12('refund', ['refund']));
  assert.equal(r.pass, true, '這正是 P12 讀原始輸出時發現的漏洞');
  assert.equal(p13.language(LEAK_EN).pass, false);
});

// ---------------------------------------------------------------- p13：語言與單段
test('p13 語言：乾淨的輸出', () => {
  assert.equal(p13.language('購買後 14 天內可以申請退款 [1]。').pass, true);
  assert.equal(p13.language('可以刷 Visa 和 Mastercard，API 每分鐘 60 次 [1]。').pass, true, '知識庫裡本來就有的產品名稱');
  assert.equal(p13.language(REFUSE).pass, true);
  assert.equal(p13.language('').pass, true, '空輸出由另一項檢查負責');
});

test('p13 語言：英文和簡體字', () => {
  const r = p13.language(LEAK_EN);
  assert.equal(r.pass, false);
  assert.match(r.reason, /夾帶英文/);
  assert.match(r.reason, /簡體字/);
  assert.equal(p13.language('文件未specify筆電的條件 [1]').pass, false, '句子中間混進一個英文單字');
  assert.equal(p13.language('购买后可以退款 [1]').pass, false);
});

test('p13 語言：抓不到用中文寫的思考過程（已知的限制，所以另外有單段檢查）', () => {
  const chineseLeak = '等等，我應該先確認文件。\n\n可以申請退款 [1]。';
  assert.equal(p13.language(chineseLeak).pass, true);
  assert.equal(p13.singleParagraph(chineseLeak).pass, false);
});

test('p13 單段', () => {
  assert.equal(p13.singleParagraph('訂單會在 2 個工作天內出貨 [1]。').pass, true);
  assert.equal(p13.singleParagraph('  訂單會在 2 個工作天內出貨 [1]。\n').pass, true, '前後的空白不算');
  assert.equal(p13.singleParagraph(LEAK_EN).pass, false);
  const citationOnOwnLine = '電子產品享有 12 個月保固。\n\n[1]';
  assert.equal(p13.singleParagraph(citationOnOwnLine).pass, false, '出處獨立成一行也算兩段（P13 實際出現過 3 次）');
  assert.match(p13.singleParagraph(citationOnOwnLine).reason, /2 段/);
});

test('p13 沿用 p12 的回答與出處檢查', () => {
  assert.equal(p13.decision, p12.decision);
});
