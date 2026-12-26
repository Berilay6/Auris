import { ERROR_CODES } from '../constants/errorCodes.js';
import { BACKEND_LOG_COMMAND, BASE_NETWORK_PROBLEMS } from '../constants/systemStatus.js';

export const BACKEND_UNREACHABLE = {
  title: 'Sunucuya ulaşılamıyor',
  detail: 'Yol ağı yüklenemedi. Backend çalışmıyor olabilir; kayıtlarına bakın.',
  command: BACKEND_LOG_COMMAND,
};

/**
 * Turns the error of loading GET /api/network into the text that the map shows:
 * `{ title, detail, command }` (`command` may be null).
 *
 * Decides by `error.code` and `error.status`, never by `error.message`.
 * - no response, or a response without a JSON body (an Nginx 502/504 page
 *   while the backend is down) → backend unreachable
 * - 503 BASE_NETWORK_MISSING / BASE_NETWORK_CORRUPT → the setup texts and
 *   commands of the setup screen (constants/systemStatus.js)
 * - anything else → a general message with the HTTP status
 */
export function describeNetworkError(error) {
  if (error?.code === ERROR_CODES.BASE_NETWORK_MISSING) {
    return { ...BASE_NETWORK_PROBLEMS.missing };
  }
  if (error?.code === ERROR_CODES.BASE_NETWORK_CORRUPT) {
    return { ...BASE_NETWORK_PROBLEMS.corrupt };
  }
  if (error?.status == null || error?.body == null) {
    return { ...BACKEND_UNREACHABLE };
  }
  return {
    title: 'Yol ağı yüklenemedi',
    detail: `Sunucu beklenmeyen bir hata döndürdü (HTTP ${error.status}).`,
    command: BACKEND_LOG_COMMAND,
  };
}
