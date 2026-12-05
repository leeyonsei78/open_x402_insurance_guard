// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {InsuranceSettlement} from "../src/InsuranceSettlement.sol";
import {MockUSDC} from "../src/MockUSDC.sol";
import {TestBase} from "./TestBase.sol";

contract InsuranceSettlementTest is TestBase {
    uint256 private constant PAYER_KEY =
        0xA11CE00000000000000000000000000000000000000000000000000000000001;

    MockUSDC private token;
    InsuranceSettlement private settlement;
    address private payer;
    address private beneficiary;
    bytes32 private policyId;

    function setUp() public {
        token = new MockUSDC();
        payer = vm.addr(PAYER_KEY);
        beneficiary = address(0xBEEF);
        policyId = keccak256("policy-1");
        token.mint(payer, 1_000_000);
        settlement = new InsuranceSettlement(address(token), address(this), 500_000);
        settlement.setPolicyCoverageLimit(policyId, 750_000);
        vm.warp(1_000);
    }

    function testSettlementEnforcesClaimAndCoverageLimits() public {
        bytes32 claimId = keccak256("claim-1");
        bytes32 nonce = keccak256("authorization-1");
        uint256 amount = 250_000;
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(payer, amount, 0, 2_000, nonce);
        InsuranceSettlement.TransferAuthorization memory authorization =
            InsuranceSettlement.TransferAuthorization(
                payer,
                beneficiary,
                amount,
                0,
                2_000,
                nonce,
                v,
                r,
                s
            );
        bool settled = settlement.settle(
            claimId,
            policyId,
            authorization
        );

        assertTrue(settled);
        assertEq(token.balanceOf(beneficiary), amount);
        (, uint256 paidToDate, bool configured) = settlement.policyAccounts(policyId);
        assertTrue(configured);
        assertEq(paidToDate, amount);
        assertTrue(settlement.settledClaims(claimId));
    }

    function testSettlementRejectsDuplicateClaim() public {
        bytes32 claimId = keccak256("claim-duplicate");
        bytes32 nonce = keccak256("authorization-duplicate");
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(payer, 100, 0, 2_000, nonce);
        InsuranceSettlement.TransferAuthorization memory authorization =
            InsuranceSettlement.TransferAuthorization(
                payer,
                beneficiary,
                100,
                0,
                2_000,
                nonce,
                v,
                r,
                s
            );
        settlement.settle(
            claimId,
            policyId,
            authorization
        );

        (bool success, bytes memory returnData) = address(settlement).call(
            abi.encodeWithSelector(
                settlement.settle.selector,
                claimId,
                policyId,
                authorization
            )
        );
        assertFalse(success);
        assertEq(
            uint256(uint32(bytes4(returnData))),
            uint256(uint32(InsuranceSettlement.ClaimAlreadySettled.selector))
        );
    }

    function testSettlementRejectsCoverageOverflow() public {
        bytes32 claimId = keccak256("claim-overflow");
        bytes32 nonce = keccak256("authorization-overflow");
        (uint8 v, bytes32 r, bytes32 s) = _signTransfer(
            payer, 750_001, 0, 2_000, nonce
        );
        InsuranceSettlement.TransferAuthorization memory authorization =
            InsuranceSettlement.TransferAuthorization(
                payer,
                beneficiary,
                750_001,
                0,
                2_000,
                nonce,
                v,
                r,
                s
            );

        (bool success, bytes memory returnData) = address(settlement).call(
            abi.encodeWithSelector(
                settlement.settle.selector,
                claimId,
                policyId,
                authorization
            )
        );
        assertFalse(success);
        assertEq(
            uint256(uint32(bytes4(returnData))),
            uint256(uint32(InsuranceSettlement.TransactionLimitExceeded.selector))
        );
    }

    function _signTransfer(
        address from,
        uint256 value,
        uint256 validAfter,
        uint256 validBefore,
        bytes32 nonce
    ) private returns (uint8 v, bytes32 r, bytes32 s) {
        bytes32 structHash = keccak256(
            abi.encode(
                token.TRANSFER_WITH_AUTHORIZATION_TYPEHASH(),
                from,
                beneficiary,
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
