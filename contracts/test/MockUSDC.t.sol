// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {MockUSDC} from "../src/MockUSDC.sol";
import {TestBase} from "./TestBase.sol";

contract MockUSDCTest is TestBase {
    uint256 private constant PAYER_KEY =
        0xA11CE00000000000000000000000000000000000000000000000000000000001;

    MockUSDC private token;
    address private payer;
    address private recipient;

    function setUp() public {
        token = new MockUSDC();
        payer = vm.addr(PAYER_KEY);
        recipient = address(0xBEEF);
        token.mint(payer, 1_000_000);
        vm.warp(1_000);
    }

    function testTransferWithAuthorizationHappyPath() public {
        bytes32 nonce = keccak256("mock-nonce-1");
        uint256 amount = 250_000;
        uint256 validAfter = 0;
        uint256 validBefore = 2_000;
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(
            payer,
            recipient,
            amount,
            validAfter,
            validBefore,
            nonce
        );

        bool transferred = token.transferWithAuthorization(
            payer,
            recipient,
            amount,
            validAfter,
            validBefore,
            nonce,
            v,
            r,
            s
        );

        assertTrue(transferred);
        assertEq(token.balanceOf(payer), 750_000);
        assertEq(token.balanceOf(recipient), amount);
        assertTrue(token.authorizationState(payer, nonce));
    }

    function testTransferWithAuthorizationCannotReplay() public {
        bytes32 nonce = keccak256("mock-nonce-replay");
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(
            payer,
            recipient,
            100,
            0,
            2_000,
            nonce
        );
        token.transferWithAuthorization(payer, recipient, 100, 0, 2_000, nonce, v, r, s);

        (bool success, bytes memory returnData) = address(token).call(
            abi.encodeWithSelector(
                token.transferWithAuthorization.selector,
                payer,
                recipient,
                100,
                0,
                2_000,
                nonce,
                v,
                r,
                s
            )
        );
        assertFalse(success);
        assertEq(
            uint256(uint32(bytes4(returnData))),
            uint256(uint32(MockUSDC.AuthorizationAlreadyUsed.selector))
        );
    }

    function testTransferWithAuthorizationRejectsInvalidSigner() public {
        bytes32 nonce = keccak256("mock-nonce-invalid");
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(
            address(0xCAFE),
            recipient,
            100,
            0,
            2_000,
            nonce
        );

        (bool success, ) = address(token).call(
            abi.encodeWithSelector(
                token.transferWithAuthorization.selector,
                payer,
                recipient,
                100,
                0,
                2_000,
                nonce,
                v,
                r,
                s
            )
        );
        assertFalse(success);
    }

    function _signTransfer(
        address from,
        address to,
        uint256 value,
        uint256 validAfter,
        uint256 validBefore,
        bytes32 nonce
    ) private returns (uint8 v, bytes32 r, bytes32 s) {
        bytes32 structHash = keccak256(
            abi.encode(
                token.TRANSFER_WITH_AUTHORIZATION_TYPEHASH(),
                from,
                to,
                value,
                validAfter,
                validBefore,
                nonce
            )
        );
        bytes32 digest = keccak256(
            abi.encodePacked("\x19\x01", token.DOMAIN_SEPARATOR(), structHash)
        );
        return vm.sign(PAYER_KEY, digest);
    }
}

