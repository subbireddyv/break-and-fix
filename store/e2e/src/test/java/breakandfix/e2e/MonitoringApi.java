package breakandfix.e2e;

import java.io.IOException;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;

/** Reads monitoring data through the same HTTP APIs that other programs use. */
final class MonitoringApi {

    /** The longest that monitoring data may take to become readable. */
    static final Duration FRESHNESS = Duration.ofSeconds(15);

    private static final HttpClient HTTP = HttpClient.newHttpClient();

    private MonitoringApi() {
    }

    static String queryMetrics(String promQl) {
        return get("http://localhost:9090/api/v1/query?query=" + encode(promQl));
    }

    static String queryLogs(String logQl) {
        return get("http://localhost:3100/loki/api/v1/query_range?limit=1000&query=" + encode(logQl));
    }

    static String logLabels() {
        return get("http://localhost:3100/loki/api/v1/labels");
    }

    static String trace(String traceId) {
        return get("http://localhost:3200/api/v2/traces/" + traceId);
    }

    static String grafana(String path) {
        return get("http://localhost:3000" + path);
    }

    private static String encode(String value) {
        return URLEncoder.encode(value, StandardCharsets.UTF_8);
    }

    private static String get(String url) {
        HttpRequest request = HttpRequest.newBuilder(URI.create(url)).timeout(Duration.ofSeconds(10)).build();
        try {
            return HTTP.send(request, HttpResponse.BodyHandlers.ofString()).body();
        } catch (IOException e) {
            throw new IllegalStateException("Could not read " + url, e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }
}
