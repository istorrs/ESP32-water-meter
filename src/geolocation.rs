use anyhow::Result;
use serde::{Deserialize, Serialize};

/// Geolocation data from IP API
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct GeoLocation {
    pub ip: String,
    pub city: String,
    pub region: String,
    pub region_code: String,
    pub country: String,
    pub country_code: String,
    pub postal: String,
    pub latitude: f64,
    pub longitude: f64,
    pub timezone: String,
    pub org: String,
}

/// WiFi scan result for location context
#[derive(Debug, Clone, Serialize, Deserialize)]
pub struct WifiScanResult {
    pub ssid: String,
    pub signal_strength: i8,
    pub channel: u8,
}

/// Fetch geolocation from ipapi.co
pub fn fetch_geolocation() -> Result<GeoLocation> {
    log::info!("📍 Fetching geolocation from ipapi.co...");

    // Use esp-idf HTTP client with TLS
    use esp_idf_svc::http::client::{Configuration, EspHttpConnection};

    // Use default CA bundle for HTTPS
    let http_config = Configuration {
        use_global_ca_store: true,
        crt_bundle_attach: Some(esp_idf_svc::sys::esp_crt_bundle_attach),
        ..Default::default()
    };

    let mut client = EspHttpConnection::new(&http_config)?;

    // Make HTTPS GET request
    let url = "https://ipapi.co/json";
    client.initiate_request(
        esp_idf_svc::http::Method::Get,
        url,
        &[("Accept", "application/json")],
    )?;

    // Submit request
    client.initiate_response()?;

    // Read response
    let status = client.status();
    log::info!("📍 Geolocation API response status: {}", status);

    if status != 200 {
        anyhow::bail!("Geolocation API returned status {}", status);
    }

    // Read response body
    let mut buf = vec![0u8; 2048];
    let bytes_read = client.read(&mut buf)?;
    let response_text = std::str::from_utf8(&buf[..bytes_read])?;

    log::info!("📍 Geolocation response: {}", response_text);

    // Parse JSON
    let geo: GeoLocation = serde_json::from_str(response_text)?;
    log::info!(
        "✅ Geolocation: {}, {} ({}, {})",
        geo.city,
        geo.region_code,
        geo.latitude,
        geo.longitude
    );

    Ok(geo)
}

/// Perform WiFi scan and return top networks
pub fn scan_wifi_networks(wifi: &mut crate::wifi::WifiManager) -> Result<Vec<WifiScanResult>> {
    log::info!("📡 Scanning WiFi networks for location context...");

    let aps = wifi.scan()?;

    // Convert to simplified format, take top 10 by signal strength
    let mut results: Vec<WifiScanResult> = aps
        .iter()
        .map(|ap| WifiScanResult {
            ssid: if ap.ssid.is_empty() {
                "<hidden>".to_string()
            } else {
                ap.ssid.to_string()
            },
            signal_strength: ap.signal_strength,
            channel: ap.channel,
        })
        .collect();

    // Sort by signal strength (strongest first)
    results.sort_by(|a, b| b.signal_strength.cmp(&a.signal_strength));

    // Take top 10
    results.truncate(10);

    log::info!("✅ WiFi scan complete: {} networks found", results.len());

    Ok(results)
}
