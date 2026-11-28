    .text
    .p2align 6
    .globl branch_kernel
    .type branch_kernel,@function
branch_kernel:
    .cfi_startproc
    xorl %eax, %eax
    jmp .Ltest
.Lhot:
    addq $3, %rax
    jmp .Llatch
.Ltest:
    incl %edx
    testl %edx, %esi
    jz .Lcold
    jmp .Lhot
.Llatch:
    decq %rdi
    jne .Ltest
    retq
.Lcold:
    addq $7, %rax
    jmp .Llatch
    .cfi_endproc
    .size branch_kernel, .-branch_kernel

    .p2align 6
    .globl far_branch_kernel
    .type far_branch_kernel,@function
far_branch_kernel:
    .cfi_startproc
    xorl %eax, %eax
    jmp .Lfar_test
.Lfar_hot:
    addq $3, %rax
    jmp .Lfar_latch
.Lfar_test:
    incl %edx
    testl %edx, %esi
    jz .Lfar_cold
    jmp .Lfar_hot
.Lfar_latch:
    decq %rdi
    jne .Lfar_test
    retq
.Lfar_mix:
    # The rare path computes an additional checksum. Its code separates the
    # conditional target from the test and forces the input to use rel32.
    movl %edx, %ecx
    .rept 32
    imull $1664525, %ecx, %ecx
    addl $1013904223, %ecx
    .endr
    addq %rcx, %rax
    jmp .Lfar_latch
.Lfar_cold:
    addq $7, %rax
    jmp .Lfar_mix
    .cfi_endproc
    .size far_branch_kernel, .-far_branch_kernel

    .p2align 6
    .globl fallthrough_kernel
    .type fallthrough_kernel,@function
fallthrough_kernel:
    .cfi_startproc
    xorl %eax, %eax
.Lft_test:
    incl %edx
    testl %edx, %esi
    jz .Lft_cold
.Lft_hot:
    addq $3, %rax
.Lft_latch:
    decq %rdi
    jne .Lft_test
    retq
.Lft_cold:
    addq $7, %rax
    jmp .Lft_latch
    .cfi_endproc
    .size fallthrough_kernel, .-fallthrough_kernel

    .p2align 6
    .globl protected_kernel
    .type protected_kernel,@function
protected_kernel:
    .cfi_startproc
    xorl %eax, %eax
    testl $1, %edx
    jnz .Lprotect_test
.Lprotect_hot:
    addq $3, %rax
    jmp .Lprotect_latch
.Lprotect_test:
    incl %edx
    testl %edx, %esi
    jz .Lprotect_cold
    jmp .Lprotect_hot
.Lprotect_latch:
    decq %rdi
    jne .Lprotect_test
    retq
.Lprotect_cold:
    addq $7, %rax
    jmp .Lprotect_latch
    .cfi_endproc
    .size protected_kernel, .-protected_kernel

    .section .note.GNU-stack,"",@progbits
