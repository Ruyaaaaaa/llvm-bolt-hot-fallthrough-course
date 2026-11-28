local rounds = assert(tonumber(arg[1]))
local seed = assert(tonumber(arg[2]))
local digest = 0
for round = 1, rounds do
    local values = {}
    for i = 1, 4096 do
        seed = (1103515245 * seed + 12345) & 0x7fffffff
        values[i] = seed
    end
    table.sort(values)
    for i = 1, #values, 31 do
        digest = (digest * 33 + values[i]) & 0x7fffffff
    end
end
print(digest)
