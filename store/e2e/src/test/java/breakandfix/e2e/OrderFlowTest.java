package breakandfix.e2e;

import static org.assertj.core.api.Assertions.assertThat;
import static org.awaitility.Awaitility.await;

import java.time.Duration;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class OrderFlowTest {

    private final OrdersApi orders = new OrdersApi();

    @Test
    void orderIsConfirmedWhenStockAndPaymentSucceed() {
        TestProduct product = TestProduct.withStock(10);

        OrdersApi.Response order = placeAndWait(product, 3, "test-card");

        assertThat(order.orderStatus()).isEqualTo("CONFIRMED");
        assertThat(product.available()).isEqualTo(7);
        assertThat(payment(order.orderId())).isEqualTo("APPROVED 3000");
    }

    @Test
    void declinedPaymentReleasesStockAndRejectsOrder() {
        TestProduct product = TestProduct.withStock(10);

        OrdersApi.Response order = placeAndWait(product, 3, "test-card-declined");

        assertThat(order.orderStatus()).isEqualTo("REJECTED");
        assertThat(order.rejectionReason()).isEqualTo("PAYMENT_DECLINED");
        assertThat(product.available()).isEqualTo(10);
        assertThat(reservationStatus(order.orderId())).isEqualTo("RELEASED");
        assertThat(payment(order.orderId())).isEqualTo("DECLINED 3000");
    }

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

    private static String reservationStatus(UUID orderId) {
        return StoreDatabase.as("inventory")
                .sql("SELECT status FROM inventory.reservations WHERE order_id = ?")
                .param(orderId)
                .query(String.class)
                .single();
    }

    private static String payment(UUID orderId) {
        return StoreDatabase.as("payments")
                .sql("SELECT status || ' ' || amount_cents FROM payments.payments WHERE order_id = ?")
                .param(orderId)
                .query(String.class)
                .single();
    }
}
