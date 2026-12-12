# ==============================================================
# Mindanao Construction Supply Network Mapping System
# File:        src/hash_table.py
# Description: Hash table with separate chaining (own linked list),
#              polynomial rolling hash (base 37), prime capacity that is
#              never equal to the base, auto-resize.
# Group members: Feevol Into
# ==============================================================

MAX_LOAD_FACTOR = 0.75
# Base 37 (D-022). The old base 31 equalled the default capacity 31, so
# base % capacity == 0 and only the LAST character decided the bucket.
# A capacity equal to the base has the same flaw, so it is always skipped.
HASH_BASE = 37


# --------------------------------------------------------------
# SECTION: Prime helpers (capacity is always prime)
# --------------------------------------------------------------
def is_prime(number):
    """Trial division up to the square root; enough for table sizes."""
    if number < 2:
        return False
    divisor = 2
    while divisor * divisor <= number:
        if number % divisor == 0:
            return False
        divisor += 1
    return True


def next_prime(number):
    """Smallest prime >= number (and >= 2)."""
    candidate = number if number > 2 else 2
    while not is_prime(candidate):
        candidate += 1
    return candidate


def pick_capacity(number):
    """Smallest prime >= number that is not equal to HASH_BASE.
    If capacity == base, then base % capacity == 0 and every character except
    the last is multiplied away, so the table would cluster badly (D-022)."""
    capacity = next_prime(number)
    if capacity == HASH_BASE:
        capacity = next_prime(capacity + 1)
    return capacity


# --------------------------------------------------------------
# SECTION: Chain node (singly linked list)
# --------------------------------------------------------------
class ChainNode:
    """One entry in a bucket's chain.
    key = normalized name (used for matching), original_name = as first given
    (shown back to the user), value = stored data, next = next node or None."""

    def __init__(self, key, original_name, value, next_node=None):
        self.key = key
        self.original_name = original_name
        self.value = value
        self.next = next_node


# --------------------------------------------------------------
# SECTION: Hash table
# --------------------------------------------------------------
class HashTable:
    def __init__(self, capacity=31):
        self._capacity = pick_capacity(capacity)
        self._buckets = [None] * self._capacity   # each slot: head ChainNode or None
        self._size = 0

    # ---------- key handling ----------
    @staticmethod
    def normalize_key(name):
        """Strip, collapse inner whitespace, lowercase, so
        '  Davao   MAIN supply ' and 'davao main supply' are the same key."""
        return " ".join(name.split()).lower()

    def hash_key(self, key):
        """Polynomial rolling hash, base 37 (HASH_BASE), on the normalized key.
        Reducing mod capacity at every step keeps the numbers small."""
        normalized = self.normalize_key(key)
        hash_value = 0
        for character in normalized:
            hash_value = (hash_value * HASH_BASE + ord(character)) % self._capacity
        return hash_value

    # ---------- core operations ----------
    def put(self, name, value):
        """Insert, or overwrite the value if the key is already present."""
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
            self._buckets[index] = new_node
        else:
            last.next = new_node           # append at tail so positions stay stable
        self._size += 1

        if self.load_factor() > MAX_LOAD_FACTOR:
            self._resize(pick_capacity(2 * self._capacity))

    def get(self, name):
        node = self._find_node(name)
        return None if node is None else node.value

    def contains(self, name):
        return self._find_node(name) is not None

    def remove(self, name):
        """Unlink the node from its chain. True if something was removed."""
        key = self.normalize_key(name)
        index = self.hash_key(key)
        previous = None
        current = self._buckets[index]
        while current is not None:
            if current.key == key:
                if previous is None:
                    self._buckets[index] = current.next
                else:
                    previous.next = current.next
                self._size -= 1
                return True
            previous = current
            current = current.next
        return False

    # ---------- size information ----------
    def size(self):
        return self._size

    def capacity(self):
        return self._capacity

    def load_factor(self):
        return self._size / self._capacity

    # ---------- demo / inspection helpers ----------
    def locate(self, name):
        """(bucket_index, position_in_chain) with position counted from 0,
        or None if the key is not stored. Used to show hashing in the demo."""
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
        names = []
        for head in self._buckets:
            current = head
            while current is not None:
                names.append(current.original_name)
                current = current.next
        return names

    # ---------- internals ----------
    def _find_node(self, name):
        key = self.normalize_key(name)
        current = self._buckets[self.hash_key(key)]
        while current is not None:
            if current.key == key:
                return current
            current = current.next
        return None

    def _resize(self, new_capacity):
        """Rehash every entry into a bigger bucket list. Each key's bucket
        depends on the capacity, so every entry must be placed again."""
        old_buckets = self._buckets
        self._capacity = new_capacity
        self._buckets = [None] * new_capacity
        self._size = 0
        for head in old_buckets:
            current = head
            while current is not None:
                self._insert_without_resize(current.key, current.original_name,
                                            current.value)
                current = current.next

    def _insert_without_resize(self, key, original_name, value):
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
