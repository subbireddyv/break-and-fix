package breakandfix.e2e;

import com.jayway.jsonpath.JsonPath;
import java.time.Instant;
import java.util.List;

/** What the monitoring data shows about the store since a given moment. */
record Clues(
        boolean inventoryQueriesAreSlow,
        boolean paymentsAreFailing,
        boolean inventoryLostAReader,
        boolean inventoryWaitsForALock,
        boolean anotherServiceWaitsForALock,
        boolean messagesWaitForInventory,
        boolean messagesWaitForPayments,
        boolean paymentPermissionIsLogged,
        boolean slowQueryIsTraced,
        boolean failedPaymentIsTraced) {

    static final Clues SLOW_QUERY = new Clues(true, false, false, true, false, true, false, false, true, false);
    static final Clues PAYMENT_ERRORS = new Clues(false, true, false, false, false, false, true, true, false, true);
    static final Clues CONSUMER_STOPPED = new Clues(false, false, true, false, false, true, false, false, false, false);

    static Clues since(Instant start) {
        return new Clues(
                MonitoringApi.metric("histogram_quantile(0.95, sum by (le) "
                        + "(rate(jdbc_query_seconds_bucket{service='inventory'}[20s])))") > 1,
                MonitoringApi.metric("sum(rate(spring_kafka_listener_seconds_count"
                        + "{service='payments', error!='none'}[20s]))") > 0,
                MonitoringApi.metric("kafka_consumergroup_members{consumergroup='inventory'}") == 1,
                MonitoringApi.metric("database_sessions_waiting_for_lock{service='inventory'}") > 0,
                MonitoringApi.metric("sum(database_sessions_waiting_for_lock{service!='inventory'})") > 0,
                waitingFor("inventory") >= 5,
                waitingFor("payments") >= 5,
                !logs("{service_name=\"payments\"} |= \"permission denied for table payments\"", start).isEmpty(),
                !traces("{resource.service.name=\"inventory\" && name=\"query\" && duration>2s}", start).isEmpty(),
                !traces("{resource.service.name=\"payments\" && name=\"stock-reserved process\" && status=error}", start)
                        .isEmpty());
    }

    private static double waitingFor(String service) {
        return MonitoringApi.metric("sum(kafka_consumergroup_lag{consumergroup='" + service + "'})");
    }

    private static List<Object> logs(String logQl, Instant start) {
        return JsonPath.read(MonitoringApi.queryLogsSince(logQl, start), "$.data.result");
    }

    // Tempo uses the start time only to choose which files to search, so older steps have to be left out here.
    private static List<String> traces(String traceQl, Instant start) {
        List<String> stepTimes = JsonPath.read(MonitoringApi.searchTracesSince(traceQl, start),
                "$.traces[*].spanSets[*].spans[*].startTimeUnixNano");
        return stepTimes.stream().filter(time -> Long.parseLong(time) / 1_000_000 >= start.toEpochMilli()).toList();
    }
}
