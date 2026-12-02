import { log } from "../log.js";

export interface TelegramConfig {
  token: string | null;
  chatId: string | null;
  adminChatId: string | null;
}

export function readTelegramConfig(env: NodeJS.ProcessEnv): TelegramConfig {
  const token = blankToNull(env.TELEGRAM_BOT_TOKEN);
  const chatId = blankToNull(env.TELEGRAM_CHAT_ID);
  const admin = blankToNull(env.TELEGRAM_ADMIN_CHAT_ID);
  return { token, chatId, adminChatId: admin ?? chatId };
}

export async function sendTelegram(
  config: TelegramConfig,
  chatId: string | null,
  text: string,
): Promise<boolean> {
  if (!config.token || !chatId) {
    log("warn", "Telegram is not configured. The message was only written to the log.", {
      text: text.slice(0, 500),
    });
    return false;
  }
  const response = await fetch(`https://api.telegram.org/bot${config.token}/sendMessage`, {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({ chat_id: chatId, text, disable_web_page_preview: false }),
  });
  if (!response.ok) {
    const body = await response.text();
    throw new Error(`Telegram returned ${response.status}: ${body.slice(0, 300)}`);
  }
  return true;
}

function blankToNull(value: string | undefined): string | null {
  const trimmed = value?.trim();
  return trimmed ? trimmed : null;
}
