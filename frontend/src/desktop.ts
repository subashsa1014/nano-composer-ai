import { open } from '@tauri-apps/plugin-dialog';
import { invoke } from '@tauri-apps/api/core';

export type DesktopInfo = { name: string; version: string; platform: string };

export async function getDesktopInfo(): Promise<DesktopInfo> {
  return invoke<DesktopInfo>('desktop_info');
}

export async function readTextFile(path: string): Promise<string> {
  return invoke<string>('read_text_file', { path });
}

export async function writeTextFile(path: string, content: string): Promise<void> {
  return invoke('write_text_file', { request: { path, content } });
}

export async function chooseXmlFile(): Promise<{ path: string; content: string } | null> {
  const selected = await open({
    multiple: false,
    filters: [{ name: 'JATS XML', extensions: ['xml'] }, { name: 'All files', extensions: ['*'] }],
  });
  if (!selected || Array.isArray(selected)) return null;
  const path = typeof selected === 'string' ? selected : String((selected as unknown as { path: string }).path);
  const content = await readTextFile(path);
  return { path, content };
}
