package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.params.ParameterizedTest;
import org.junit.jupiter.params.provider.ValueSource;

class DashboardTest {

    @Test
    void dashboardOpensWithoutLogin() {
        assertThat(MonitoringApi.grafana("/api/dashboards/uid/store")).contains("Recent orders");
    }

    @ParameterizedTest
    @ValueSource(strings = {"prometheus", "loki", "tempo"})
    void dashboardCanReachItsDataSources(String dataSource) {
        assertThat(MonitoringApi.grafana("/api/datasources/uid/" + dataSource + "/health")).contains("\"OK\"");
    }
}
