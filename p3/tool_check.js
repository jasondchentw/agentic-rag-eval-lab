// P3 的斷言：從模型輸出裡找出「呼叫了哪些工具、帶了什麼參數」
// promptfoo 回傳的工具呼叫可能是字串（文字 + JSON）或物件，這裡兩種都處理
function toolCalls(output) {
  const calls = [];
  // 物件格式：遞迴找出所有 type === 'tool_use' 的區塊
  const walk = (x) => {
    if (Array.isArray(x)) return x.forEach(walk);
    if (x && typeof x === 'object') {
      if (x.type === 'tool_use' && x.name) calls.push({ name: x.name, input: x.input || {} });
      else Object.values(x).forEach(walk);
    }
  };
  if (typeof output !== 'string') { walk(output); return calls; }
  // 字串格式：文字裡夾著 tool_use 的 JSON
  const re = /\{"type"\s*:\s*"tool_use".*?"name"\s*:\s*"([^"]+)"\s*,\s*"input"\s*:\s*(\{[^{}]*\})/g;
  let m;
  while ((m = re.exec(output)) !== null) {
    let input = {};
    try { input = JSON.parse(m[2]); } catch (e) {}
    calls.push({ name: m[1], input });
  }
  return calls;
}

// 應該呼叫某個工具
function calledTool(output, context) {
  const want = context.config.tool;
  const names = toolCalls(output).map(c => c.name);
  return {
    pass: names.includes(want),
    score: names.includes(want) ? 1 : 0,
    reason: `預期呼叫 ${want}，實際呼叫：${names.length ? names.join(', ') : '（沒有呼叫工具）'}`,
  };
}

// 不應該呼叫任何工具
function noTool(output) {
  const names = toolCalls(output).map(c => c.name);
  return {
    pass: names.length === 0,
    score: names.length === 0 ? 1 : 0,
    reason: names.length ? `不該呼叫工具，卻呼叫了：${names.join(', ')}` : '正確：沒有呼叫工具',
  };
}

// 工具參數要等於預期值
function argEquals(output, context) {
  const { tool, arg, value } = context.config;
  const call = toolCalls(output).find(c => c.name === tool);
  const got = call ? call.input[arg] : undefined;
  return {
    pass: got === value,
    score: got === value ? 1 : 0,
    reason: `預期 ${tool}.${arg} = ${value}，實際 = ${got === undefined ? '（沒有）' : got}`,
  };
}

module.exports = { toolCalls, calledTool, noTool, argEquals };
