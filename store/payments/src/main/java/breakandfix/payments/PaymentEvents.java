package breakandfix.payments;

import java.util.UUID;
import org.springframework.kafka.annotation.KafkaListener;
import org.springframework.stereotype.Component;
import tools.jackson.databind.json.JsonMapper;

@Component
class PaymentEvents {

    record StockReserved(UUID orderId, long amountCents, String paymentMethod) {
    }

    private final PaymentService service;
    private final JsonMapper json;

    PaymentEvents(PaymentService service, JsonMapper json) {
        this.service = service;
        this.json = json;
    }

    @KafkaListener(topics = "stock-reserved")
    void onStockReserved(String payload) {
        StockReserved message = json.readValue(payload, StockReserved.class);
        service.charge(message.orderId(), message.amountCents(), message.paymentMethod());
    }
}
