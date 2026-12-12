# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/hash_table.py
# Description: Hash table with separate chaining (own linked list),
#              polynomial rolling hash (base 37), prime capacity that is
#              never equal to the base, auto-resize.
# Group members: Feevol Into
# ==============================================================
"""Hand-built hash table used to look up any facility by name.

Layer: core (`src/`), standard library only, and no Python dict or set.
Called by: `src/network.py`, which stores one NodeInfo per facility here,
so `network.find("Davao Main Supply")` is a hash-table lookup.

Key idea: a name is turned into a bucket number with a polynomial rolling
hash. The buckets are a plain Python list; each bucket holds the head of a
singly linked list of ChainNode objects ("separate chaining"), so two names
that land in the same bucket simply sit one after the other in that chain.
When the table gets more than 75% full it grows to a bigger prime capacity
and every entry is placed again. Average lookup, insert and remove are O(1);
the worst case (everything in one chain) is O(n).
"""

# --------------------------------------------------------------
# SECTION: Tuning constants
# --------------------------------------------------------------
# How full the table may get before it grows, and the base of the hash.
MAX_LOAD_FACTOR = 0.75
# Base 37 (D-022). The old base 31 equalled the default capacity 31, so
# base % capacity == 0 and only the LAST character decided the bucket.
# A capacity equal to the base has the same flaw, so it is always skipped.
HASH_BASE = 37


# --------------------------------------------------------------
# SECTION: Prime helpers (capacity is always prime)
# --------------------------------------------------------------
# A prime capacity spreads the hash values evenly over the buckets, because
# it shares no factor with the hash base or with patterns in the keys.
def is_prime(number):
    """Return True if `number` is a prime number.

    How: trial division by every divisor from 2 up to the square root; if
    none divides evenly, the number is prime. Enough for table sizes.

    Args:
        number: any int.
    Returns:
        bool. Numbers below 2 are not prime.
    Time: O(sqrt(number)).
    """
    if number < 2:
        return False
    divisor = 2
    while divisor * divisor <= number:   # a factor above sqrt pairs with one below it
        if number % divisor == 0:
            return False
        divisor += 1
    return True


def next_prime(number):
    """Return the smallest prime that is >= `number` (and at least 2).

    How: start at `number` and count upwards until is_prime() says yes.

    Args:
        number: any int.
    Returns:
        int, a prime. Example: next_prime(62) == 67.
    """
    candidate = number if number > 2 else 2
    while not is_prime(candidate):
        candidate += 1
    return candidate


def pick_capacity(number):
    """Return the smallest prime >= `number` that is not equal to HASH_BASE.

    If capacity == base, then base % capacity == 0 and every character except
    the last is multiplied away, so the table would cluster badly (D-022).

    Args:
        number: the wanted minimum number of buckets.
    Returns:
        int, a prime capacity different from 37.
    """
    capacity = next_prime(number)
    if capacity == HASH_BASE:
        capacity = next_prime(capacity + 1)
    return capacity


# --------------------------------------------------------------
# SECTION: Chain node (singly linked list)
# --------------------------------------------------------------
# One link in a bucket's chain. The table never uses Python's own dict:
# collisions are handled by linking these nodes together.
class ChainNode:
    """One entry in a bucket's chain.
    key = normalized name (used for matching), original_name = as first given
    (shown back to the user), value = stored data, next = next node or None."""

    def __init__(self, key, original_name, value, next_node=None):
        """Create a chain node.

        Args:
            key: normalized name, e.g. "davao main supply".
            original_name: the name exactly as first given, e.g. "Davao Main Supply".
            value: whatever is stored (NodeInfo in this project).
            next_node: the following ChainNode in the bucket, or None at the tail.
        """
        self.key = key
        self.original_name = original_name
        self.value = value
        self.next = next_node


# --------------------------------------------------------------
# SECTION: Hash table
# --------------------------------------------------------------
# The table itself: a list of bucket heads, plus the hash function and the
# put / get / contains / remove operations that walk the chains.
class HashTable:
    """Name -> value map built from a bucket list and linked chains.

    Names are matched case-insensitively and ignore extra spaces (see
    normalize_key). Capacity is always prime and never 37. The table grows
    (about doubles) whenever size / capacity goes above 0.75.

    Average time: put, get, contains, remove are O(1); keys() and
    bucket_lengths() are O(capacity + size).
    """

    def __init__(self, capacity=31):
        """Create an empty table.

        Args:
            capacity: wanted number of buckets; rounded up to a usable prime
                by pick_capacity (31 stays 31).
        """
        self._capacity = pick_capacity(capacity)
        self._buckets = [None] * self._capacity   # each slot: head ChainNode or None
        self._size = 0                            # number of stored entries

    # ---------- key handling ----------
    @staticmethod
    def normalize_key(name):
        """Strip, collapse inner whitespace, lowercase, so
        '  Davao   MAIN supply ' and 'davao main supply' are the same key.

        Args:
            name: str as typed or loaded.
        Returns:
            str, the normalized key.
        """
        return " ".join(name.split()).lower()

    def hash_key(self, key):
        """Polynomial rolling hash, base 37 (HASH_BASE), on the normalized key.

        How: start at 0; for each character c, hash = (hash * 37 + ord(c))
        mod capacity. Reducing mod capacity at every step keeps the numbers
        small. Worked example with capacity 31 and key "ab":
            after 'a': (0 * 37 + 97) % 31 = 4
            after 'b': (4 * 37 + 98) % 31 = 246 % 31 = 29  -> bucket 29

        Args:
            key: a name (normalized again here, so raw names are safe too).
        Returns:
            int bucket index in 0 .. capacity-1.
        Time: O(length of the key).
        """
        normalized = self.normalize_key(key)
        hash_value = 0
        for character in normalized:
            hash_value = (hash_value * HASH_BASE + ord(character)) % self._capacity
        return hash_value

    # ---------- core operations ----------
    def put(self, name, value):
        """Insert, or overwrite the value if the key is already present.

        How: hash the normalized name to a bucket, walk its chain; if the key
        is found, replace the value; otherwise append a new ChainNode at the
        tail. If the load factor then passes 0.75, grow the table.

        Args:
            name: the key as given (its original spelling is kept for keys()).
            value: data to store.
        Returns:
            None.
        Time: O(1) on average (O(n) when a resize happens).
        """
        key = self.normalize_key(name)
        index = self.hash_key(key)
        current = self._buckets[index]
        last = None
        while current is not None:
            if current.key == key:
                current.value = value      # overwrite, size unchanged
                return
            last = current
            current = current.next

        new_node = ChainNode(key, name, value)
        if last is None:
            self._buckets[index] = new_node   # empty bucket: node becomes the head
        else:
            last.next = new_node           # append at tail so positions stay stable
        self._size += 1

        if self.load_factor() > MAX_LOAD_FACTOR:
            self._resize(pick_capacity(2 * self._capacity))

    def get(self, name):
        """Return the value stored under `name`, or None if it is not stored.

        Matching is case-insensitive and ignores extra spaces. Time: O(1) average.
        """
        node = self._find_node(name)
        return None if node is None else node.value

    def contains(self, name):
        """Return True if `name` is stored in the table. Time: O(1) average."""
        return self._find_node(name) is not None

    def remove(self, name):
        """Unlink the node from its chain. True if something was removed.

        How: walk the bucket's chain while remembering the previous node;
        when the key is found, point the previous node (or the bucket head)
        past it.

        Args:
            name: the key to delete.
        Returns:
            bool, False if the key was not stored.
        Time: O(1) average.
        """
        key = self.normalize_key(name)
        index = self.hash_key(key)
        previous = None
        current = self._buckets[index]
        while current is not None:
            if current.key == key:
                if previous is None:
                    self._buckets[index] = current.next   # removing the head
                else:
                    previous.next = current.next          # skip over the node
                self._size -= 1
                return True
            previous = current
            current = current.next
        return False

    # ---------- size information ----------
    def size(self):
        """Return the number of stored entries (int)."""
        return self._size

    def capacity(self):
        """Return the current number of buckets (int, always prime)."""
        return self._capacity

    def load_factor(self):
        """Return size / capacity (float). Kept at or below 0.75 by put()."""
        return self._size / self._capacity

    # ---------- demo / inspection helpers ----------
    def locate(self, name):
        """(bucket_index, position_in_chain) with position counted from 0,
        or None if the key is not stored. Used to show hashing in the demo.

        Args:
            name: the key to find.
        Returns:
            tuple (int, int) or None.
        """
        key = self.normalize_key(name)
        index = self.hash_key(key)
        position = 0
        current = self._buckets[index]
        while current is not None:
            if current.key == key:
                return (index, position)
            position += 1
            current = current.next
        return None

    def bucket_lengths(self):
        """Return a list with the chain length of every bucket, in bucket order.

        Used by the demo to show how evenly the names are spread.
        Time: O(capacity + size).
        """
        lengths = []
        for head in self._buckets:
            count = 0
            current = head
            while current is not None:
                count += 1
                current = current.next
            lengths.append(count)
        return lengths

    def keys(self):
        """Return every stored name, in its original spelling, as a list.

        Order is bucket order, then chain order (not alphabetical).
        Time: O(capacity + size).
        """
        names = []
        for head in self._buckets:
            current = head
            while current is not None:
                names.append(current.original_name)
                current = current.next
        return names

    # ---------- internals ----------
    def _find_node(self, name):
        """Return the ChainNode whose key matches `name`, or None.

        How: normalize, hash to a bucket, then walk that one chain.
        Shared by get() and contains(). Time: O(1) average.
        """
        key = self.normalize_key(name)
        current = self._buckets[self.hash_key(key)]
        while current is not None:
            if current.key == key:
                return current
            current = current.next
        return None

    def _resize(self, new_capacity):
        """Rehash every entry into a bigger bucket list. Each key's bucket
        depends on the capacity, so every entry must be placed again.

        Args:
            new_capacity: the new prime number of buckets.
        Returns:
            None. Time: O(old capacity + size).
        """
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * new_capacity
        self._size = 0          # recounted by _insert_without_resize below
        for head in old_buckets:
            current = head
            while current is not None:
                self._insert_without_resize(current.key, current.original_name,
                                            current.value)
                current = current.next

    def _insert_without_resize(self, key, original_name, value):
        """Append an entry to its bucket's tail without checking the load factor.

        Used only by _resize: the keys are already known to be unique, so no
        duplicate check is needed, and resizing again mid-resize must not happen.

        Args:
            key: the already-normalized key.
            original_name: the name as first given.
            value: the stored data.
        """
        index = self.hash_key(key)
        new_node = ChainNode(key, original_name, value)
        if self._buckets[index] is None:
            self._buckets[index] = new_node
        else:
            tail = self._buckets[index]
            while tail.next is not None:
                tail = tail.next
            tail.next = new_node
        self._size += 1
