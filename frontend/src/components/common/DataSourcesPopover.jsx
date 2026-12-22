import { NYC_OPEN_DATA_URL, OSM_COPYRIGHT_URL } from '../../constants/mapConfig.js';

const NYC_TRAFFIC_COUNTS_URL = 'https://data.cityofnewyork.us/d/7ym2-wayt';
const NYC_TERMS_URL = 'https://www.nyc.gov/home/terms-of-use.page';

function ExternalLink({ href, children }) {
  return (
    <a href={href} target="_blank" rel="noopener noreferrer">
      {children}
    </a>
  );
}

/**
 * "About / Data sources" disclosure in the sidebar. Lists the data licences
 * that the map and the simulation inputs rely on. Static text only.
 */
export default function DataSourcesPopover() {
  return (
    <details className="data-sources">
      <summary className="data-sources__toggle">Hakkında / Veri kaynakları</summary>
      <div className="data-sources__body">
        <dl>
          <dt>Yol ağı ve harita</dt>
          <dd>
            &copy; <ExternalLink href={OSM_COPYRIGHT_URL}>OpenStreetMap</ExternalLink> contributors.
            Open Database License (ODbL) 1.0 ile lisanslıdır.
          </dd>

          <dt>Trafik sayımları</dt>
          <dd>
            <ExternalLink href={NYC_OPEN_DATA_URL}>NYC Open Data</ExternalLink>:{' '}
            <ExternalLink href={NYC_TRAFFIC_COUNTS_URL}>
              Automated Traffic Volume Counts
            </ExternalLink>{' '}
            (NYC DOT). <ExternalLink href={NYC_TERMS_URL}>Kullanım koşulları</ExternalLink>.
          </dd>
        </dl>
        <p className="data-sources__note">
          Yazılım lisansları için depodaki <code>THIRD_PARTY_NOTICES.md</code> dosyasına bakın.
        </p>
      </div>
    </details>
  );
}
