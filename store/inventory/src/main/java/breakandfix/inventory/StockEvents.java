package breakandfix.inventory;

import java.util.UUID;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
class StockEvents {

    record OrderPlaced(UUID orderId, String sku, int quantity, String paymentMethod) {
    }

    record PaymentDeclined(UUID orderId, String reason) {
    }

    private final StockService service;
    private final JsonMapper json;

    StockEvents(StockService service, JsonMapper json) {
        this.service = service;
        this.json = json;
    }

    @KafkaListener(id = "order-placed", idIsGroup = false, topics = "order-placed")
    void onOrderPlaced(String payload) {
        OrderPlaced message = json.readValue(payload, OrderPlaced.class);
        service.reserve(message.orderId(), message.sku(), message.quantity(), message.paymentMethod());
    }

    @KafkaListener(topics = "payment-declined")
    void onPaymentDeclined(String payload) {
        PaymentDeclined message = json.readValue(payload, PaymentDeclined.class);
        service.release(message.orderId(), message.reason());
    }
}
