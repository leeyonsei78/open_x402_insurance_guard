// SPDX-License-Identifier: MIT
pragma solidity ^0.8.24;

interface IERC3009Token {
    function transferWithAuthorization(
        address from,
        address to,
        uint256 value,
        uint256 validAfter,
        uint256 validBefore,
        bytes32 nonce,
        uint8 v,
        bytes32 r,
        bytes32 s
    ) external returns (bool);
}

/// @title InsuranceSettlement
/// @notice Local settlement boundary that adds claim and coverage invariants.
/// @dev The policy gate remains off-chain in the simulator. This contract is a
///      second, deterministic safety boundary for duplicate claims and limits.
contract InsuranceSettlement {
    struct PolicyAccount {
        uint256 coverageLimit;
        uint256 paidToDate;
        bool configured;
    }

    struct TransferAuthorization {
        address from;
        address to;
        uint256 amount;
        uint256 validAfter;
        uint256 validBefore;
        bytes32 nonce;
        uint8 v;
        bytes32 r;
        bytes32 s;
    }

    IERC3009Token public immutable token;
    address public owner;
    address public facilitator;
    uint256 public immutable perTransactionLimit;

    mapping(bytes32 => PolicyAccount) public policyAccounts;
    mapping(bytes32 => bool) public settledClaims;

    error NotOwner();
    error NotFacilitator();
    error ClaimAlreadySettled();
    error TransactionLimitExceeded();
    error CoverageLimitExceeded();
    error PolicyNotConfigured();
    error TokenTransferFailed();
    error InvalidAddress();

    event FacilitatorUpdated(address indexed previousFacilitator, address indexed newFacilitator);
    event PolicyCoverageConfigured(bytes32 indexed policyId, uint256 coverageLimit);
    event InsurancePaymentSettled(
        bytes32 indexed claimId,
        bytes32 indexed policyId,
        address indexed from,
        address to,
        uint256 amount,
        uint256 cumulativePaid
    );

    modifier onlyOwner() {
        if (msg.sender != owner) revert NotOwner();
        _;
    }

    modifier onlyFacilitator() {
        if (msg.sender != facilitator) revert NotFacilitator();
        _;
    }

    constructor(address token_, address facilitator_, uint256 perTransactionLimit_) {
        if (token_ == address(0) || facilitator_ == address(0)) revert InvalidAddress();
        token = IERC3009Token(token_);
        owner = msg.sender;
        facilitator = facilitator_;
        perTransactionLimit = perTransactionLimit_;
    }

    function setFacilitator(address newFacilitator) external onlyOwner {
        if (newFacilitator == address(0)) revert InvalidAddress();
        address previous = facilitator;
        facilitator = newFacilitator;
        emit FacilitatorUpdated(previous, newFacilitator);
    }

    function setPolicyCoverageLimit(bytes32 policyId, uint256 coverageLimit) external onlyOwner {
        policyAccounts[policyId].coverageLimit = coverageLimit;
        policyAccounts[policyId].configured = true;
        emit PolicyCoverageConfigured(policyId, coverageLimit);
    }

    function settle(
        bytes32 claimId,
        bytes32 policyId,
        TransferAuthorization calldata authorization
    ) external onlyFacilitator returns (bool) {
        if (settledClaims[claimId]) revert ClaimAlreadySettled();
        if (authorization.amount > perTransactionLimit) revert TransactionLimitExceeded();

        PolicyAccount storage policy = policyAccounts[policyId];
        if (!policy.configured) revert PolicyNotConfigured();
        uint256 newPaid = policy.paidToDate + authorization.amount;
        if (newPaid > policy.coverageLimit) revert CoverageLimitExceeded();

        bool transferred = token.transferWithAuthorization(
            authorization.from,
            authorization.to,
            authorization.amount,
            authorization.validAfter,
            authorization.validBefore,
            authorization.nonce,
            authorization.v,
            authorization.r,
            authorization.s
        );
        if (!transferred) revert TokenTransferFailed();

        settledClaims[claimId] = true;
        policy.paidToDate = newPaid;
        emit InsurancePaymentSettled(
            claimId,
            policyId,
            authorization.from,
            authorization.to,
            authorization.amount,
            newPaid
        );
        return true;
    }
}
