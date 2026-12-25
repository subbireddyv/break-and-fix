package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderFlowTest {

    private final OrdersApi orders = new OrdersApi();

    @Test
    void orderIsRejectedWhenThereIsNotEnoughStock() {
        TestProduct product = TestProduct.withStock(2);

        OrdersApi.Response order = placeAndWait(product, 3, "test-card");

        assertThat(order.orderStatus()).isEqualTo("REJECTED");
        assertThat(order.rejectionReason()).isEqualTo("OUT_OF_STOCK");
        assertThat(product.available()).isEqualTo(2);
    }

    private OrdersApi.Response placeAndWait(TestProduct product, int quantity, String paymentMethod) {
        UUID orderId = orders.place(UUID.randomUUID().toString(), product.sku(), quantity, paymentMethod).orderId();
        return await().atMost(Duration.ofSeconds(20))
                .until(() -> orders.get(orderId), order -> !order.orderStatus().equals("PENDING"));
    }
}
