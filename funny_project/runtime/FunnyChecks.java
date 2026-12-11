public final class FunnyChecks {
    private FunnyChecks() {}
    public static void check(boolean condition, String position) {
        if (!condition) throw new AssertionError("Funny annotation failed at " + position);
    }
}
