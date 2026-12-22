import { DEFAULT_DEMAND_WINDOW, DEMAND_MISSING_MESSAGE } from '../../constants/systemStatus.js';

/**
 * Warning strip above the map when the demand artifacts of the default time
 * window are missing. The map stays usable; only simulation needs the demand.
 *
 * @param {object} props
 * @param {Record<string, string>} props.demand `demand` field of GET /api/system/status
 */
export default function DemandWarningBanner({ demand }) {
  if (demand?.[DEFAULT_DEMAND_WINDOW] === 'ok') {
    return null;
  }

  return (
    <div className="demand-warning" role="status">
      {DEMAND_MISSING_MESSAGE}
    </div>
  );
}
