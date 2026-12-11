import java.util.Arrays;
public final class ImmutableIntArray {
    private final int[] data;
    private ImmutableIntArray(int[] data) { this.data = data; }
    public static ImmutableIntArray of(int... values) { return copyOf(values); }
    public static ImmutableIntArray copyOf(int[] values) { return new ImmutableIntArray(values.clone()); }
    public int length() { return data.length; }
    public int get(int index) { return data[index]; }
    public ImmutableIntArray with(int index, int value) {
        int[] next = data.clone(); next[index] = value; return new ImmutableIntArray(next);
    }
    public int[] toArray() { return data.clone(); }
    public String toString() { return Arrays.toString(data); }
}
