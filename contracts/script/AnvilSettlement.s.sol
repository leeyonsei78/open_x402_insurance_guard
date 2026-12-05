// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

import {InsuranceSettlement} from "../src/InsuranceSettlement.sol";
import {MockUSDC} from "../src/MockUSDC.sol";

interface ScriptVm {
    function envUint(string calldata name) external returns (uint256);
    function addr(uint256 privateKey) external returns (address);
    function sign(uint256 privateKey, bytes32 digest)
        external
        returns (uint8 v, bytes32 r, bytes32 s);
    function startBroadcast(uint256 privateKey) external;
    function stopBroadcast() external;
}

/// @notice Deploy and settle synthetic claims on a local Anvil chain.
/// @dev The broadcaster key is supplied only via ANVIL_PRIVATE_KEY at runtime.
contract AnvilSettlementScript {
    ScriptVm private constant vm =
        ScriptVm(address(uint160(uint256(keccak256("hevm cheat code")))));

    uint256 private constant PAYER_KEY =
        0xA11CE00000000000000000000000000000000000000000000000000000000001;
    uint256 private constant PAYMENT_AMOUNT = 1_000_000;
    uint256 private constant COVERAGE_LIMIT = 20_000_000;

    function run() external {
        uint256 broadcasterKey = vm.envUint("ANVIL_PRIVATE_KEY");
        address broadcaster = vm.addr(broadcasterKey);
        address payer = vm.addr(PAYER_KEY);

        vm.startBroadcast(broadcasterKey);
        MockUSDC token = new MockUSDC();
        InsuranceSettlement settlement =
            new InsuranceSettlement(address(token), broadcaster, 5_000_000);
        token.mint(payer, COVERAGE_LIMIT);
        bytes32 policyId = keccak256("anvil-policy");
        settlement.setPolicyCoverageLimit(policyId, COVERAGE_LIMIT);
        vm.stopBroadcast();

        for (uint256 index = 0; index < 5; index++) {
            bytes32 claimId = keccak256(abi.encode("anvil-claim", index));
            InsuranceSettlement.TransferAuthorization memory authorization =
                _authorization(token, payer, broadcaster, index);

            vm.startBroadcast(broadcasterKey);
            settlement.settle(claimId, policyId, authorization);
            vm.stopBroadcast();
        }
    }

    function _authorization(
        MockUSDC token,
        address payer,
        address recipient,
        uint256 index
    ) private returns (InsuranceSettlement.TransferAuthorization memory) {
        bytes32 nonce = keccak256(abi.encode("anvil-nonce", index));
        uint256 validAfter = block.timestamp > 0 ? block.timestamp - 1 : 0;
        uint256 validBefore = block.timestamp + 3_600;
        bytes32 structHash = keccak256(
            abi.encode(
                token.TRANSFER_WITH_AUTHORIZATION_TYPEHASH(),
                payer,
                recipient,
                PAYMENT_AMOUNT,
                validAfter,
                validBefore,
                nonce
            )
        );
        bytes32 digest =
            keccak256(abi.encodePacked("\x19\x01", token.DOMAIN_SEPARATOR(), structHash));
        (uint8 v, bytes32 r, bytes32 s) = vm.sign(PAYER_KEY, digest);
        return InsuranceSettlement.TransferAuthorization(
            payer,
            recipient,
            PAYMENT_AMOUNT,
            validAfter,
            validBefore,
            nonce,
            v,
            r,
            s
        );
    }
}
