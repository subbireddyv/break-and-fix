package breakandfix.orders;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

record OrderRequest(
        @NotBlank @Size(max = 100) String sku,
        @Min(1) @Max(1000) int quantity,
        @NotBlank @Size(max = 100) String paymentMethod) {

    boolean matches(Order order) {
        return sku.equals(order.sku())
                && quantity == order.quantity()
                && paymentMethod.equals(order.paymentMethod());
    }
}
