package breakandfix.orders;

import java.util.UUID;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
class OrderEvents {

    record PaymentApproved(UUID orderId) {
    }

    record StockRejected(UUID orderId, String reason) {
    }

    record StockReleased(UUID orderId, String reason) {
    }

    private final OrderService service;
    private final JsonMapper json;

    OrderEvents(OrderService service, JsonMapper json) {
        this.service = service;
        this.json = json;
    }

    @KafkaListener(topics = "payment-approved")
    void onPaymentApproved(String payload) {
        service.confirm(json.readValue(payload, PaymentApproved.class).orderId());
    }

    @KafkaListener(topics = "stock-rejected")
    void onStockRejected(String payload) {
        StockRejected message = json.readValue(payload, StockRejected.class);
        service.reject(message.orderId(), message.reason());
    }

    // A declined order is rejected only here, so REJECTED always means the stock is already back.
    @KafkaListener(topics = "stock-released")
    void onStockReleased(String payload) {
        StockReleased message = json.readValue(payload, StockReleased.class);
        service.reject(message.orderId(), message.reason());
    }
}
