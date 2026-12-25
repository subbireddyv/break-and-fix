package breakandfix.payments;

import java.util.UUID;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

/** Simulates charging a card. No real payment provider is called. */
@Service
class PaymentService {

    record PaymentApproved(UUID orderId) {
    }

    record PaymentDeclined(UUID orderId, String reason) {
    }

    private static final Logger log = LoggerFactory.getLogger(PaymentService.class);
    private static final String APPROVED_METHOD = "test-card";

    private final PaymentRepository payments;
    private final Outbox outbox;

    PaymentService(PaymentRepository payments, Outbox outbox) {
        this.payments = payments;
        this.outbox = outbox;
    }

    @Transactional
    public void charge(UUID orderId, long amountCents, String paymentMethod) {
        boolean approved = APPROVED_METHOD.equals(paymentMethod);
        if (!payments.insert(orderId, amountCents, approved)) {
            log.info("Order {} already has a payment, ignoring repeated message", orderId);
            return;
        }
        if (approved) {
            outbox.add("payment-approved", orderId, new PaymentApproved(orderId));
            log.info("Charged {} cents for order {}", amountCents, orderId);
        } else {
            outbox.add("payment-declined", orderId, new PaymentDeclined(orderId, "PAYMENT_DECLINED"));
            log.info("Payment declined for order {}", orderId);
        }
    }
}
