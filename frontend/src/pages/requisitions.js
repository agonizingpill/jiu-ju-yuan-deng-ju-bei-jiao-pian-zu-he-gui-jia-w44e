import {request} from '../api.js';
import {el, display} from '../dom.js';
import {dataView, status} from '../widgets.js';

const COLUMNS = [
  {name: 'code', label: '领片单号'},
  {name: 'box', label: '片盒'},
  {name: 'status', label: '状态'},
  {name: 'total_deviation', label: '总偏差'},
  {name: 'allocation', label: '配片'}
];

// 走台灯位默认取自光台复测曲线，色差上限按灯位单独给。
const DEFAULT_LAMPS = [
  {name: 'L1', curve: 'SP-10', target: '', limit: '0.03'},
  {name: 'L2', curve: 'SP-00', target: '', limit: '0.03'}
];

function lampRow(lamp) {
  const row = el('tr', {},
    el('td', {}, el('input', {name: 'name', required: '', value: lamp.name})),
    el('td', {}, el('input', {name: 'curve', value: lamp.curve})),
    el('td', {}, el('input', {name: 'target', value: lamp.target,
      placeholder: '0.8, 0.48, 0.23, 0.12'})),
    el('td', {}, el('input', {name: 'limit', type: 'number', step: 'any', min: '0',
      required: '', value: lamp.limit})),
    el('td', {}, el('button', {type: 'button', class: 'quiet'}, '删除')));
  row.querySelector('button').addEventListener('click', () => row.remove());
  return row;
}

function parseTarget(text) {
  if (!text.trim()) return null;
  const parts = text.split(',').map(x => Number(x.trim()));
  if (parts.length !== 4 || parts.some(x => !Number.isFinite(x) || x < 0 || x > 1)) return undefined;
  return parts;
}

function collectLamps(table) {
  return [...table.tBodies[0].rows].map(row => {
    const field = name => row.querySelector(`input[name="${name}"]`).value.trim();
    const lamp = {name: field('name'), limit: Number(field('limit'))};
    const target = parseTarget(field('target'));
    if (target === undefined) throw new Error(`灯位 ${lamp.name || '?'} 的四波段目标须为 0 到 1 的四个数`);
    const curve = field('curve');
    if (!target === !curve) throw new Error(`灯位 ${lamp.name || '?'} 须给出目标曲线或四波段目标之一`);
    if (target) lamp.target = target;
    if (curve) lamp.curve = curve;
    return lamp;
  });
}

function allocationText(order) {
  return order.allocation.map(x => `${x.lamp}←${x.sheets.join('+')}`).join('，');
}

function submitForm(refresh) {
  const notice = status('');
  const button = el('button', {type: 'submit'}, '提交领片单');
  const table = el('table', {},
    el('thead', {}, el('tr', {},
      el('th', {scope: 'col'}, '灯位'), el('th', {scope: 'col'}, '目标曲线'),
      el('th', {scope: 'col'}, '或四波段目标'), el('th', {scope: 'col'}, '色差上限'),
      el('th', {scope: 'col'}, '操作'))),
    el('tbody', {}, DEFAULT_LAMPS.map(lampRow)));
  const form = el('form', {class: 'action', id: 'requisitions_submit'},
    el('h3', {}, '按目标曲线提交走台领片单'),
    el('p', {}, '每盏最多两片；同片不分给两盏灯，各灯色差不得超上限。配不齐整场则一片也不出盒。'),
    el('div', {class: 'fields'},
      el('label', {}, el('span', {}, '领片单号'), el('input', {name: 'code', required: '', value: 'REQ-1'})),
      el('label', {}, el('span', {}, '片盒'), el('input', {name: 'box', required: '', value: 'BOX-W'}))),
    el('div', {class: 'scroll'}, table),
    el('p', {}, el('button', {type: 'button', class: 'quiet'}, '增加灯位')),
    button, notice);

  form.querySelector('p button').addEventListener('click', () =>
    table.tBodies[0].append(lampRow({name: 'L' + (table.tBodies[0].rows.length + 1),
      curve: '', target: '', limit: '0.05'})));

  form.addEventListener('submit', async event => {
    event.preventDefault();
    button.disabled = true;
    notice.className = 'status';
    try {
      const data = await request('/requisitions/submit', {
        code: form.elements.code.value.trim(), box: form.elements.box.value.trim(), lamps: collectLamps(table)
      });
      notice.textContent = `单 ${data.code} · 总偏差 ${display(data.total_deviation)} · ${allocationText(data)}`;
      notice.classList.add('ok');
      await refresh();
    } catch (error) {
      notice.textContent = error.message;
      notice.classList.add('error');
    } finally { button.disabled = false; }
  });
  return form;
}

function replayForm() {
  const notice = status('');
  const button = el('button', {type: 'submit'}, '查询原配片');
  const form = el('form', {class: 'action', id: 'requisitions_read'},
    el('h3', {}, '按原单号重试'),
    el('p', {}, '没收到回执时用原单号重试，仍返回当时那套配片，不重复出盒。'),
    el('div', {class: 'fields'},
      el('label', {}, el('span', {}, '领片单号'), el('input', {name: 'code', required: '', value: 'REQ-1'}))),
    button, notice);
  form.addEventListener('submit', async event => {
    event.preventDefault();
    button.disabled = true;
    notice.className = 'status';
    try {
      const data = await request('/requisitions/' + encodeURIComponent(form.elements.code.value.trim()));
      notice.textContent = `单 ${data.code} · 状态 ${display(data.status)} · ${allocationText(data)}`;
      notice.classList.add('ok');
    } catch (error) {
      notice.textContent = error.message;
      notice.classList.add('error');
    } finally { button.disabled = false; }
  });
  return form;
}

/** 归盒页面内嵌的走台领片段：领片单台账与提交/重试表单。 */
export function requisitionSection(role) {
  const ledger = el('section', {class: 'ledger', 'aria-label': '走台领片单'});
  const refresh = async () => {
    try {
      const rows = await request('/requisitions');
      ledger.replaceChildren(el('h2', {}, '走台领片单'), dataView(rows, COLUMNS, 'stack'));
    } catch (error) { ledger.replaceChildren(status(error.message, 'error')); }
  };
  const forms = [];
  if (['operator', 'reviewer'].includes(role)) forms.push(submitForm(refresh));
  forms.push(replayForm());
  const section = el('div', {class: 'work flip'},
    ledger, el('section', {class: 'actions'}, forms));
  refresh();
  return section;
}
