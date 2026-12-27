package breakandfix.e2e;

import com.jayway.jsonpath.JsonPath;
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.UUID;

final class OrdersApi {

    record Response(int status, String body) {

        UUID orderId() {
            return UUID.fromString(JsonPath.read(body, "$.id"));
        }

        String orderStatus() {
            return JsonPath.read(body, "$.status");
        }

        String rejectionReason() {
            return JsonPath.read(body, "$.rejectionReason");
        }
    }

    private static final URI ORDERS = URI.create("http://localhost:8081/orders");

    private final HttpClient http = HttpClient.newHttpClient();

    Response place(String idempotencyKey, String sku, int quantity, String paymentMethod) {
        return place(idempotencyKey, sku, quantity, paymentMethod, TestTrace.create());
    }

    Response place(String idempotencyKey, String sku, int quantity, String paymentMethod, TestTrace trace) {
        String body = """
                {"sku": "%s", "quantity": %d, "paymentMethod": "%s"}
                """.formatted(sku, quantity, paymentMethod);
        return send(HttpRequest.newBuilder(ORDERS)
                .header("Content-Type", "application/json")
                .header("Idempotency-Key", idempotencyKey)
                .header("traceparent", trace.header())
                .POST(HttpRequest.BodyPublishers.ofString(body)));
    }

    Response get(UUID orderId) {
        return send(HttpRequest.newBuilder(URI.create(ORDERS + "/" + orderId)));
    }

    /** Many of these would otherwise push the traces of real orders out of a search. */
    Response getWithoutTrace(UUID orderId) {
        return send(HttpRequest.newBuilder(URI.create(ORDERS + "/" + orderId))
                .header("traceparent", TestTrace.create().notRecordedHeader()));
    }

    private Response send(HttpRequest.Builder request) {
        try {
            HttpResponse<String> response = http.send(
                    request.timeout(Duration.ofSeconds(10)).build(), HttpResponse.BodyHandlers.ofString());
            return new Response(response.statusCode(), response.body());
        } catch (IOException e) {
            throw new IllegalStateException("The store is not reachable. Start it with docker compose up first.", e);
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
            throw new IllegalStateException(e);
        }
    }
}
