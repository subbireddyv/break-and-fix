package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import com.jayway.jsonpath.JsonPath;
import java.util.List;
import java.util.UUID;

/** Log lines of the three services, as returned by Loki. */
record StoreLogs(String response) {

    private static final String ALL_SERVICES = "{service_name=~\"orders|inventory|payments\"}";

    static StoreLogs withTraceId(String traceId) {
        return new StoreLogs(MonitoringApi.queryLogs(ALL_SERVICES + " | trace_id=\"" + traceId + "\""));
    }

    static StoreLogs mentioning(UUID orderId) {
        return new StoreLogs(MonitoringApi.queryLogs(ALL_SERVICES + " |= \"" + orderId + "\""));
    }

    List<String> lines() {
        return JsonPath.read(response, "$.data.result[*].values[*][1]");
    }

    List<String> services() {
        return JsonPath.read(response, "$.data.result[*].stream.service_name");
    }

    void assertAllHaveTraceId(String traceId) {
        List<String> traceIds = JsonPath.read(response, "$.data.result[*].stream.trace_id");
        assertThat(traceIds).containsOnly(traceId).hasSameSizeAs(services());
    }
}
