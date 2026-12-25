package breakandfix.orders;

import java.util.UUID;

record Order(UUID id, String sku, int quantity, String paymentMethod, String status, String rejectionReason) {
}
