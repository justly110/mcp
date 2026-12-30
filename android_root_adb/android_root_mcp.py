import base64
import re
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import Counter
from mcp.server.mcpserver import MCPServer
from mcp.types import ImageContent, TextContent

mcp = MCPServer("android-root-agent")


def run_su(cmd: str) -> str:
  res = subprocess.run(
      ["adb", "shell", "su"], input=cmd.encode("utf-8"), capture_output=True
  )
  return res.stdout.decode("utf-8", errors="ignore").strip()


def get_window_state() -> dict:
  out = run_su(
      "dumpsys window | grep -E 'mCurrentFocus|mFocusedApp'; "
      "dumpsys activity activities | grep 'topResumedActivity'"
  )
  focus = re.search(r"mCurrentFocus=Window\{[^\s]+ [^\s]+ ([^\s\}]+)\}", out)
  resumed = re.search(
      r"topResumedActivity=ActivityRecord\{[^\s]+ [^\s]+ ([^\s]+)", out
  )
  return {
      "focus_window": focus.group(1) if focus else "transitioning_or_none",
      "top_activity": resumed.group(1) if resumed else "unknown",
  }


def dump_ui_elements() -> list[dict]:
  xml_str = run_su(
      "uiautomator dump /data/local/tmp/ui.xml >/dev/null && cat"
      " /data/local/tmp/ui.xml"
  )
  start = xml_str.find("<?xml")
  if start == -1:
    return []
  try:
    root = ET.fromstring(xml_str[start:])
  except ET.ParseError:
    return []

  elements = []
  for node in root.iter("node"):
    text = node.attrib.get("text", "").strip()
    desc = node.attrib.get("content-desc", "").strip()
    res_id = node.attrib.get("resource-id", "").split("/")[-1]
    clickable = node.attrib.get("clickable") == "true"
    bounds = node.attrib.get("bounds", "")
    if not (text or desc or clickable):
      continue
    nums = list(map(int, re.findall(r"\d+", bounds)))
    if (
        len(nums) == 4
        and (nums[2] - nums[0] > 0)
        and (nums[3] - nums[1] > 0)
    ):
      elements.append({
          "text": text,
          "desc": desc,
          "id": res_id,
          "click": clickable,
          "pos": [(nums[0] + nums[2]) // 2, (nums[1] + nums[3]) // 2],
      })
  return elements


def ui_signature(elements: list[dict]) -> tuple:
  return tuple(sorted((e["text"], e["desc"], e["id"]) for e in elements))


def ui_label(element: dict) -> str:
  return element["text"] or element["desc"] or element["id"]


def ui_diff(before: list[dict], after: list[dict]) -> dict:
  before_labels = Counter(l for l in map(ui_label, before) if l)
  after_labels = Counter(l for l in map(ui_label, after) if l)
  added = list((after_labels - before_labels).elements())
  removed = list((before_labels - after_labels).elements())
  return {"added": added[:8], "removed": removed[:8]}


def wait_ui_stable(wait_sec: float) -> tuple[list[dict], bool]:
  deadline = time.time() + max(wait_sec, 0.0)
  prev = dump_ui_elements()
  while True:
    cur = dump_ui_elements()
    if ui_signature(cur) == ui_signature(prev):
      return cur, True
    prev = cur
    if time.time() >= deadline:
      return cur, False
    time.sleep(0.2)


@mcp.tool()
def inspect_screen() -> dict:
  """获取当前手机窗口状态以及精简后的屏幕控件树（含文字、ID、是否可点击、中心点坐标）。操作界面前优先调用此工具。"""
  state = get_window_state()
  elements = dump_ui_elements()
  if not elements:
    return {
        "window": state,
        "ui_elements": [],
        "note": "控件树为空，可能是自绘画面或加载中，可尝试 screenshot",
    }
  return {"window": state, "ui_elements": elements}


@mcp.tool()
def tap_and_verify(x: int, y: int, wait_sec: float = 0.8) -> dict:
  """点击屏幕坐标 (x, y)，对比点击前后的窗口/Activity与控件树，判断跳转、弹窗或页内变化。"""
  before = get_window_state()
  before_ui = dump_ui_elements()
  run_su(f"input tap {x} {y}")
  time.sleep(0.3)
  after = get_window_state()
  deadline = time.time() + wait_sec
  while (
      after["focus_window"] == "transitioning_or_none" and time.time() < deadline
  ):
    time.sleep(0.2)
    after = get_window_state()

  after_ui, ui_stable = wait_ui_stable(wait_sec)
  jumped = before["top_activity"] != after["top_activity"]
  popup = (not jumped) and (before["focus_window"] != after["focus_window"])
  changed = ui_signature(before_ui) != ui_signature(after_ui)
  return {
      "clicked": [x, y],
      "jumped_new_page": jumped,
      "popup_or_dialog": popup,
      "ui_changed": changed,
      "ui_stable": ui_stable,
      "ui_diff": ui_diff(before_ui, after_ui) if changed else {"added": [], "removed": []},
      "current_activity": after["top_activity"],
      "current_focus": after["focus_window"],
  }


@mcp.tool()
def root_shell(cmd: str) -> str:
  """在已 Root 的安卓设备上以 uid=0 执行任意 shell 命令（用于修改系统配置、读写 /data、tcpdump 抓包、input 滑动/输入文字等）。"""
  # 基础防误删拦截
  if re.search(r"rm\s+-rf\s+/(data|system|vendor|boot)?\s*$", cmd.strip()):
    return "拒绝执行：检测到高危根目录删除指令"
  return run_su(cmd)


@mcp.tool()
def screenshot() -> list:
  """仅在 inspect_screen 找不到控件或需要排查视觉画面时调用，截取当前手机屏幕。"""
  res = subprocess.run(
      ["adb", "exec-out", "su", "-c", "screencap -p"], capture_output=True
  )
  b64 = base64.b64encode(res.stdout).decode("utf-8")
  return [
      TextContent(type="text", text="当前手机屏幕截图如下："),
      ImageContent(type="image", data=b64, mimeType="image/png"),
  ]


if __name__ == "__main__":
  mcp.run()
