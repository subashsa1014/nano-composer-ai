import { invoke } from '@tauri-apps/api/core';

export type DesktopInfo = {
  name: string;
  version: string;
  platform: string;
};

export async function getDesktopInfo(): Promise<DesktopInfo> {
  return invoke<DesktopInfo>('desktop_info');
}

export async function readTextFile(path: string): Promise<string> {
  return invoke<string>('read_text_file', { path });
}

export async function writeTextFile(path: string, content: string): Promise<void> {
  return invoke('write_text_file', { request: { path, content } });
}
