package com.example;

public class ShippingService {
    public double calculateFee(double weightKg, double distanceKm) {
        return (weightKg * 1.5) + (distanceKm * 0.1);
    }
}
