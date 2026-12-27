package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;

import com.jayway.jsonpath.JsonPath;
import java.util.ArrayList;
import java.util.Base64;
import java.util.HexFormat;
import java.util.List;
import java.util.Map;
import java.util.concurrent.ThreadLocalRandom;

/** A trace started by a test, so the test knows its id before it places an order. */
record TestTrace(String traceId, String rootSpanId) {

    private record Span(String service, String name, String id, String parentId) {
    }

    /** Every step of a confirmed order, written as service and span name. */
    static final List<String> CONFIRMED_ORDER = List.of(
            "orders: http post /orders",
            "orders: outbox publish",
            "orders: order-placed send",
            "inventory: order-placed process",
            "inventory: outbox publish",
            "inventory: stock-reserved send",
            "payments: stock-reserved process",
            "payments: outbox publish",
            "payments: payment-approved send",
            "orders: payment-approved process");

    /** Every step of an order whose payment is declined. */
    static final List<String> DECLINED_ORDER = List.of(
            "orders: http post /orders",
            "orders: outbox publish",
            "orders: order-placed send",
            "inventory: order-placed process",
            "inventory: outbox publish",
            "inventory: stock-reserved send",
            "payments: stock-reserved process",
            "payments: outbox publish",
            "payments: payment-declined send",
            "inventory: payment-declined process",
            "inventory: stock-released send",
            "orders: stock-released process");

    static TestTrace create() {
        return new TestTrace(randomHex(16), randomHex(8));
    }

    String header() {
        return "00-" + traceId + "-" + rootSpanId + "-01";
    }

    String notRecordedHeader() {
        return "00-" + traceId + "-" + rootSpanId + "-00";
    }

    List<String> steps() {
        return spans().stream().map(span -> span.service() + ": " + span.name()).toList();
    }

    void assertComplete(List<String> expectedSteps) {
        assertThat(steps()).containsAll(expectedSteps);
        List<Span> spans = spans();

        List<String> knownIds = new ArrayList<>(spans.stream().map(Span::id).toList());
        // Tempo returns ids in base64.
        knownIds.add(Base64.getEncoder().encodeToString(HexFormat.of().parseHex(rootSpanId)));
        assertThat(spans).allSatisfy(span -> assertThat(knownIds).contains(span.parentId()));
    }

    private List<Span> spans() {
        List<Span> spans = new ArrayList<>();
        List<Map<String, Object>> resources = JsonPath.read(MonitoringApi.trace(traceId), "$.trace.resourceSpans[*]");
        for (Map<String, Object> resource : resources) {
            List<String> service = JsonPath.read(
                    resource, "$.resource.attributes[?(@.key == 'service.name')].value.stringValue");
            List<Map<String, String>> found = JsonPath.read(resource, "$.scopeSpans[*].spans[*]");
            found.forEach(span -> spans.add(
                    new Span(service.getFirst(), span.get("name"), span.get("spanId"), span.get("parentSpanId"))));
        }
        return spans;
    }

    private static String randomHex(int bytes) {
        byte[] value = new byte[bytes];
        ThreadLocalRandom.current().nextBytes(value);
        return HexFormat.of().formatHex(value);
    }
}
